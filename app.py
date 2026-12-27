import os, json, html, uuid, datetime as dt, requests
from flask import Flask, request, jsonify, Response
from bot import handle

app = Flask(__name__)
SESSIONS = {}

def answer(user, text):
    reply, order = handle(SESSIONS.setdefault(user, {}), text[:500])
    if order:
        msg = f"Новый заказ от {user}\n{order}"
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
    r = answer(request.form.get("From", "?"), request.form.get("Body", ""))
    return Response(f"<Response><Message>{html.escape(r[:1500])}</Message></Response>", mimetype="text/xml")

@app.post("/chat")
def chat():
    d = request.get_json()
    return jsonify(reply=answer("web-" + str(d.get("id"))[:40], str(d.get("text", ""))))

@app.get("/")
def index():
    return """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>MK Family бот</title>
<body style="font-family:sans-serif;max-width:600px;margin:auto;padding:12px"><h3>MK Family: заказ</h3><div id=log></div>
<form id=f><input id=i style="width:75%;padding:8px" placeholder="Хочу азиатское, нас двое"><button>Отправить</button></form><script>
const id=Math.random().toString(36).slice(2)
function add(w,t){const p=document.createElement('p');p.style.whiteSpace='pre-wrap';p.textContent=w+': '+t;log.append(p);p.scrollIntoView()}
f.onsubmit=async e=>{e.preventDefault();const text=i.value;if(!text)return;i.value='';add('Вы',text)
const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,text})});add('Бот',(await r.json()).reply)}
</script>"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
