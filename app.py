import os, json, html, uuid, datetime as dt, requests
from flask import Flask, request, jsonify, Response
from bot import handle

app = Flask(__name__)
SESSIONS = {}

def answer(user, text):
    reply, order = handle(SESSIONS.setdefault(user, {}), text[:500])
    if order:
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
const id=Math.random().toString(36).slice(2)
function add(t,me){const p=document.createElement('div');p.className=me?'m me':'m';p.textContent=t;log.append(p);log.scrollTop=log.scrollHeight;return p}
async function send(text){add(text,true);const w=add('печатает…')
try{const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,text})});w.textContent=(await r.json()).reply}
catch(e){w.textContent='Нет связи. Отправьте ещё раз.'}log.scrollTop=log.scrollHeight}
f.onsubmit=e=>{e.preventDefault();const t=i.value.trim();if(t){i.value='';send(t)}}
for(const t of ['Казахское','Азиатское','Узбекское','Да','Нет','Другое','Доставка','Самовывоз','Заново']){const b=document.createElement('button');b.textContent=t;b.onclick=()=>send(t);q.append(b)}
add('Сәлеметсіз бе! Здравствуйте! 👋\\nЧто хотите заказать, на сколько человек и какой бюджет?')
</script>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
