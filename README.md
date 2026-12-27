# WhatsApp-бот MK Family

## Локально
    pip install -r requirements.txt
    python app.py          # веб-чат: http://localhost:5000

## Деплой (Render)
1. Залить папку в GitHub. Render → New Web Service.
2. Build: `pip install -r requirements.txt`
3. Start: `gunicorn -w 1 -b 0.0.0.0:$PORT app:app` (один воркер: сессии в памяти)
4. Переменные из .env.example задать в Environment.

## WhatsApp (песочница Twilio)
1. Twilio Console → Messaging → Try it out → Send a WhatsApp message.
2. С телефона отправить `join <ваш-код>` на номер песочницы.
3. Sandbox settings → When a message comes in: `https://<сайт>/whatsapp`, POST.
4. Оператор (тестовый номер) тоже должен отправить `join`.

Ссылка для жюри: `https://wa.me/14155238886?text=join%20<ваш-код>`

## Ограничения
Отвечает на русском, казахский понимает по ключевым словам. Без LLM и голоса.
Сессии сбрасываются при перезапуске. Бесплатный Render засыпает при простое.
