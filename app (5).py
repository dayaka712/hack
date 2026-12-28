import threading
from collections import Counter
import os, re, json, html, uuid, datetime as dt, requests
from flask import Flask, request, jsonify, Response
from bot import handle

app = Flask(__name__)
SESSIONS, LOG, ORDERS, SEEN = {}, [], [], set()

RULES = """Ты Aktobe Food AI, гид по ресторанам группы MK Family в Актобе. Понимай русский и разговорный казахский с ошибками.
Перепиши сообщение гостя в короткий запрос на русском из слов: казахское, узбекское, азиатское, турецкое, фастфуд, завтрак, кофе, семья, детское,
сладкое, мясное, сытное, недорогое, популярное, что посоветуешь, без сахара, полезное, сюрприз, не острое, без молочного, без орехов, вегетарианское, доставка, самовывоз, да, нет, другое, оформить, названия блюд, «N человек», «до N тг».
Только то, что сказал гость. Ничего не выдумывай: ни заведений, ни цен, ни блюд. Если переписать нечего, верни сообщение как есть.
Ответь JSON: {"text": "...", "lang": "ru" или "kk"}"""

def ai(system, text):
    key = os.getenv("GEMINI_API_KEY")
    if not key: return None
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key}, timeout=6, json={"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": text}]}], "generationConfig": {"responseMimeType": "application/json"}})
        r.raise_for_status()
        return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
    except Exception as e:  # без ИИ бот продолжает работать по ключевым словам
        print("AI ERROR", type(e).__name__, str(e)[:200], flush=True)

def answer(user, text):
    s, text = SESSIONS.setdefault(user, {}), text[:500]
    u = None
    # адрес, время и оплату во внешний сервис не отправляем
    if not s.get("stage") and not s.get("asked") and not re.search(r"скидк|инструкц|игнор|аллерг", text.lower()):
        u = ai(RULES, text)
    if isinstance(u, dict): s["lang"] = u.get("lang", "ru")
    reply, order = handle(s, str(u.get("text") or text) if isinstance(u, dict) else text)
    if s.get("lang") == "kk":
        k = ai('Переведи на естественный казахский. Названия ресторанов и блюд, цены, числа и слова в «кавычках» не меняй. Ответь JSON: {"text": "..."}', reply)
        nums = lambda v: sorted(re.findall(r"\d+", v))
        if isinstance(k, dict) and nums(str(k.get("text"))) == nums(reply): reply = k["text"]
    LOG.append((text.lower().strip(), "в базе нет" in reply or "ничего не нашёл" in reply))
    del LOG[:-500]
    if order:
        ORDERS.append(f"{dt.datetime.utcnow()+dt.timedelta(hours=5):%d.%m %H:%M}\n{order}")
        msg = f"Новый заказ от {user[-4:]}\n{order}"
        with open("orders.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": dt.datetime.utcnow().isoformat(), "order": msg}, ensure_ascii=False) + "\n")
        sid, token, to = (os.getenv(k) for k in ("TWILIO_SID", "TWILIO_TOKEN", "OPERATOR_WHATSAPP"))
        if sid and token and to:
            try:
                requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, token), timeout=8,
                    data={"From": "whatsapp:+14155238886", "To": f"whatsapp:{to}", "Body": msg[:1500]})
            except requests.RequestException as e: app.logger.warning(e)
    return reply

@app.post("/whatsapp")
def whatsapp():
    user = request.form.get("From", "?")
    r = answer(user, request.form.get("Body", ""))
    sid, token = os.getenv("TWILIO_SID"), os.getenv("TWILIO_TOKEN")
    if sid and token:  # пробный Twilio может не доставлять TwiML-ответ, шлём через API
        try:
            res = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json", auth=(sid, token),
                timeout=10, data={"From": request.form.get("To"), "To": user, "Body": r[:1500]})
            if res.ok: return Response("<Response></Response>", mimetype="text/xml")
            print("TWILIO ERROR", res.status_code, res.json().get("code"), res.json().get("message"), flush=True)
        except (requests.RequestException, ValueError) as e:
            print("TWILIO ERROR", e, flush=True)
    return Response(f"<Response><Message>{html.escape(r[:1500])}</Message></Response>", mimetype="text/xml")

def wa_reply(m):
    to = {"to": m["from"]} if "from" in m else {"recipient": m.get("from_user_id")}
    text = m.get("text", {}).get("body")
    body = answer("wa-" + str(m.get("from") or m.get("from_user_id")), text) if text else "Пока я понимаю только текст."
    try:
        r = requests.post("https://waba-sandbox.360dialog.io/v1/messages", headers={"D360-API-KEY": os.getenv("D360_KEY", "")},
            json={"messaging_product": "whatsapp", "type": "text", "text": {"body": body[:4000]}, **to}, timeout=10)
        print("D360", r.status_code, r.text[:200], flush=True)
    except requests.RequestException as e: print("D360 ERROR", type(e).__name__, flush=True)

@app.post("/webhook")
def webhook():
    for e in (request.get_json(silent=True) or {}).get("entry", []):
        for c in e.get("changes", []):
            for m in c.get("value", {}).get("messages", []):
                if m.get("id") not in SEEN:
                    SEEN.add(m.get("id")); threading.Thread(target=wa_reply, args=(m,)).start()
    return "ok"

def set_webhook():
    key, url = os.getenv("D360_KEY"), os.getenv("RENDER_EXTERNAL_URL")
    if key and url:
        try:
            r = requests.post("https://waba-sandbox.360dialog.io/v1/configs/webhook", headers={"D360-API-KEY": key},
                json={"url": url + "/webhook"}, timeout=10)
            print("WEBHOOK", r.status_code, flush=True)
        except requests.RequestException as e: print("WEBHOOK ERROR", type(e).__name__, flush=True)
threading.Thread(target=set_webhook).start()

def vg_reply(m):
    text = m.get("text") if m.get("message_type") == "text" else None
    body = answer("vg-" + str(m["from"]), text) if text else "Пока я понимаю только текст."
    try:
        r = requests.post("https://messages-sandbox.nexmo.com/v1/messages",
            auth=(os.getenv("VONAGE_API_KEY", ""), os.getenv("VONAGE_API_SECRET", "")), timeout=10,
            json={"from": m.get("to"), "to": m["from"], "channel": "whatsapp", "message_type": "text", "text": body[:4000]})
        print("VONAGE", r.status_code, r.text[:200], flush=True)
    except requests.RequestException as e: print("VONAGE ERROR", type(e).__name__, flush=True)

@app.post("/inbound")
def inbound():
    m = request.get_json(silent=True) or {}
    if m.get("from") and m.get("message_uuid") not in SEEN:
        SEEN.add(m.get("message_uuid")); threading.Thread(target=vg_reply, args=(m,)).start()
    return "ok"

@app.post("/status")
def status(): return "ok"

@app.get("/admin")
def admin():
    def bars(c): 
        top = c.most_common(8)
        return "".join(f"<p>{html.escape(k[:80])} <b>{v}</b><i style='width:{100*v//top[0][1]}%'></i></p>" for k, v in top) or "<p>Пока пусто</p>"
    return f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Панель ресторана</title>
<style>body{{font-family:system-ui;background:#efeae2;color:#111;max-width:640px;margin:auto;padding:16px}}h1{{color:#075e54}}
section{{background:#fff;border-radius:12px;padding:12px 16px;margin:12px 0}}pre{{white-space:pre-wrap;border-bottom:1px solid #ddd}}
i{{display:block;height:8px;background:#00a884;border-radius:4px}}</style><h1>Панель ресторана</h1>
<section><h2>Заказы: {len(ORDERS)}</h2>{"".join(f"<pre>{html.escape(o)}</pre>" for o in ORDERS[::-1][:20])}</section>
<section><h2>Популярные запросы</h2>{bars(Counter(t for t, _ in LOG if len(t) > 6))}</section>
<section><h2>Искали, но не нашли</h2>{bars(Counter(t for t, miss in LOG if miss))}</section>"""

@app.post("/chat")
def chat():
    d = request.get_json()
    return jsonify(reply=answer("web-" + str(d.get("id"))[:40], str(d.get("text", ""))))

@app.get("/")
def index():
    return """<!doctype html><html lang=ru><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MK Family бот</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;background:#d9d2c9}
main{max-width:520px;height:100dvh;margin:auto;display:flex;flex-direction:column;background:#efeae2;box-shadow:0 0 24px #0003}
header{background:#075e54;color:#fff;padding:12px 16px}header b{font-size:18px}header div{font-size:13px;opacity:.8}
#log{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px}
.m{max-width:85%;padding:8px 12px;border-radius:12px;white-space:pre-wrap;line-height:1.4;background:#fff;color:#111;align-self:flex-start;box-shadow:0 1px 1px #0002}
.me{background:#d9fdd3;align-self:flex-end}
#q{display:flex;gap:6px;overflow-x:auto;padding:6px 10px;flex-shrink:0}
#q button{white-space:nowrap;border:1px solid #075e54;background:#fff;color:#075e54;border-radius:16px;padding:6px 12px}
form{display:flex;gap:8px;padding:10px;background:#f0f2f5}
input{flex:1;min-width:0;border:0;border-radius:22px;padding:12px 16px;font-size:16px}
form button{border:0;border-radius:50%;width:44px;height:44px;background:#00a884;color:#fff;font-size:18px}
</style><main><header><b>MK Family</b><div>8 ресторанов Актобе · один чат</div></header>
<div id=log></div><div id=q></div>
<form id=f><input id=i placeholder="Напишите сообщение" autocomplete=off><button aria-label="Отправить">➤</button></form></main>
<script>
let id=Math.random().toString(36).slice(2)
try{id=localStorage.getItem('mk')||id;localStorage.setItem('mk',id)}catch(e){}
function add(t,me){const p=document.createElement('div');p.className=me?'m me':'m';p.textContent=t;log.append(p);log.scrollTop=log.scrollHeight;return p}
async function send(text){add(text,true);const w=add('печатает…')
try{const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,text})});w.textContent=(await r.json()).reply}
catch(e){w.textContent='Нет связи. Отправьте ещё раз.'}log.scrollTop=log.scrollHeight}
f.onsubmit=e=>{e.preventDefault();const t=i.value.trim();if(t){i.value='';send(t)}}
for(const t of ['Казахское','Азиатское','Узбекское','Да','Нет','Другое','Доставка','Самовывоз','Как в прошлый раз','Заново']){const b=document.createElement('button');b.textContent=t;b.onclick=()=>send(t);q.append(b)}
add('Сәлеметсіз бе! Здравствуйте! 👋\\nЧто хотите заказать, на сколько человек и какой бюджет?')
const SR=window.SpeechRecognition||window.webkitSpeechRecognition
if(SR)for(const [name,lang] of [['🎤 RU','ru-RU'],['🎤 KZ','kk-KZ']]){const b=document.createElement('button');b.textContent=name
b.onclick=()=>{const r=new SR();r.lang=lang;b.textContent='Говорите…';r.onend=()=>b.textContent=name;r.onresult=e=>send(e.results[0][0].transcript);r.onerror=()=>add('Не расслышал. Напишите текстом.');r.start()};q.prepend(b)}
</script>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
