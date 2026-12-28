import csv, re, json, math, datetime as dt

KZ = str.maketrans("әғқңөұүіһё", "агкноууихе")
def norm(s): return (s or "").lower().translate(KZ)

MENU = [r for r in csv.DictReader(open("menu.csv", encoding="utf-8-sig"))]
for r in MENU:
    r["price"] = int(float(r["price_kzt"]))
    r["text"] = norm(f'{r["name"]} {r["description"]} {r["composition"]}')

# кухня, адрес, открытие, закрытие (минуты от 00:00)
REST = {
 "Taksim Fast Food": ("турецкий фастфуд", "ТРЦ Keruen City", 600, 1440),
 "Wok Point": ("паназиатская кухня", "ТРЦ Keruen City", 600, 1440),
 "Friday": ("халал-фастфуд", "ТРЦ Keruen City", 600, 1440),
 "NAN Cakes&Bakes": ("завтраки, турецкая и европейская кухня", "пр. Абилкайыр-хана, 67", 420, 1500),
 "AFSONA": ("узбекская кухня", "пр. Абилкайыр-хана, 67", 540, 1560),
 "Afsona Family": ("семейный ресторан, есть детское меню", "пр. Абилкайыр-хана, 52а", 540, 1560),
 "Sarqyt": ("казахская кухня", "пр. Абилкайыр-хана, 52а", 660, 1500),
 "Traveler's Coffee": ("кофейня", "пр. Абилкайыр-хана, 67", 420, 1500),
}
CUISINE = [(r"азиат|паназ|вок\b|рамен|ролл|суши", "Wok Point"), (r"казах|казак|улттык|бешбар|куырдак", "Sarqyt"),
 (r"узбек|озбек|плов|палау|лагман|манты", "AFSONA"), (r"турец|турик|донер|дурум|пиде", "Taksim Fast Food"),
 (r"семь|отбас|детск|балалар|ребен", "Afsona Family"), (r"кофе|десерт", "Traveler's Coffee"),
 (r"завтрак|таны ас|выпеч", "NAN Cakes&Bakes"), (r"фастфуд|куриц|тауык|шницел", "Friday")]
NAMES = {"taksim|таксим":"Taksim Fast Food", "wok point|вок поинт":"Wok Point", "friday|фрайдей":"Friday", r"\bnan\b|нан кейк":"NAN Cakes&Bakes",
 "afsona family|афсона фэмили":"Afsona Family", "afsona|афсона":"AFSONA", "sarqyt|саркыт|сарыт":"Sarqyt", "traveler|тревел":"Traveler's Coffee"}
DISHES = ["пицц","бешбармак","плов","лагман","мант","донер","дурум","бургер","рамен","ролл","суши","суп","салат","шашлык","паста","куырдак","борщ","шаурм","хинкал","стейк","пельмен","вок","цезар","самс","блин","омлет","каш","сырник","чизкейк","торт","круассан","лосос","кревет","боул","сэндвич","пахлав","морожен","том.?ям"]
NUM = {"один":1,"одного":1,"бир":1,"двое":2,"двоих":2,"вдвоем":2,"два":2,"еки":2,"трое":3,"троих":3,"уш":3,"четверо":4,"четверых":4,"торт":4,"пятеро":5,"пятерых":5,"бес":5,"шестеро":6,"алты":6}
ALLERGY = {"молоч|лактоз|сутсиз|без молока":["молок","сыр","сливк","сметан","йогурт","айран","крем","моцарел"],
 "орех|жангак":["орех","арахис","фисташ","миндал","кешью"], "без лука|пиязсыз":["лук"], "морепродукт|рыб":["кревет","рыб","лосос","тунец","краб","мид","кальмар"],
 "вегетар":["мяс","кур","говя","баран","конин","рыб","лосос","кревет","колбас","пепперони","казы","фарш","бекон","тунец","краб"]}

def now(): return dt.datetime.utcnow() + dt.timedelta(hours=5)  # Актобе UTC+5
def hhmm(t): return t.strftime("%d.%m в %H:%M")
def money(n): return f"{n:,}".replace(",", " ") + " ₸"

def is_open(rest, t, delivery):
    o, c = REST[rest][2:]
    if delivery: o, c = max(o, 600), min(c, 1440)
    m = t.hour*60 + t.minute
    return o <= m <= c or o <= m+1440 <= c

def slot(rest, want=None, delivery=True):
    """Ближайшее возможное время: не раньше чем через 60 минут и в часы работы."""
    first = (now() + dt.timedelta(minutes=64)).replace(second=0, microsecond=0)
    first -= dt.timedelta(minutes=first.minute % 5)
    t = max(want, first) if want else first
    while not is_open(rest, t, delivery): t += dt.timedelta(minutes=5)
    return t

def drink(r): return bool(re.search("напит|лимонад", norm(r["category"])))
def mains(rest, s):
    out = []
    for r in MENU:
        c = norm(r["category"])
        if r["restaurant"] != rest or r["price"] < 900 or r["volume_ml"] or drink(r): continue
        if re.search("соус|комбо|компани", c): continue
        if not s.get("dish") and re.search("гарнир|хлеб|выпечк|десерт|пахлав|сладост|сладк|закуск|бургер|пицц", c) and not (rest in ("Friday", "Taksim Fast Food") and re.search("бургер|пицц", c)): continue
        if s.get("healthy") and re.search("жарен|фри|бургер|пицц|наггет|хрустящ|темпур|кляр", r["text"]+c): continue
        if (rest == "Sarqyt" and "турец" in c) or (rest == "Wok Point" and "кебаб" in c): continue
        if "детск" in c and not s.get("kids"): continue
        if "салат" in c and not s.get("healthy") and s.get("dish") != "салат": continue
        if s.get("dish") and not re.search(s["dish"], r["text"]+c): continue
        if s.get("mild") and r["spiciness"] != "неострое": continue
        if any(w in r["text"] for w in s.get("ban", [])): continue
        out.append(r)
    return out

def build(rest, s):
    pool, n = mains(rest, s), s.get("people") or 1
    if not pool: return []
    limit = (s.get("budget") or 4000*n) // n
    fit = sorted([r for r in pool if r["price"] <= limit], key=lambda r: (not (rest == "Sarqyt" and "бешбармак" in r["text"]), -r["price"]))
    if not fit: return []
    k = s.get("shift", 0) % len(fit)
    fit = fit[k:] + fit[:k]
    if rest == "Sarqyt" and "бешбармак" in fit[0]["text"]: return [fit[0]]*n
    return [fit[i % len(fit)] for i in range(n)]

def total(cart): return sum(r["price"] for r in cart)
def lines(cart):
    q = {}
    for r in cart: q.setdefault(r["id"], [r, 0])[1] += 1
    return "\n".join(f'• {r["name"]} × {c} = {money(r["price"]*c)}' + (f' ({r["spiciness_note"]})' if r["spiciness_note"] else "") for r, c in q.values())

def upsell(rest, s):
    d = [r for r in MENU if r["restaurant"] == rest and (drink(r) or "чай" in norm(r["category"])) and not any(w in r["text"] for w in s.get("ban", []))]
    prefer = ["чай"] if rest in ("AFSONA","Afsona Family","Sarqyt") else ["айран","кола"] if rest == "Taksim Fast Food" else ["кола","морс","лимонад"]
    for p in prefer:
        m = [r for r in d if re.search(rf"\b{p}", norm(r["name"]))]
        if m: return min(m, key=lambda r: r["price"])
    return min(d, key=lambda r: r["price"]) if d else None

def parse(t, s):
    m = re.search(r"(?:до|бюджет\w*|на)\s*(\d[\d ]*\d\d)|(\d[\d ]*\d\d)\s*(?:₸|тг|тенге|тенгеге)|(\d+)\s*(?:к\b|тыс|мын)", t)
    if m:
        v = int((m[1] or m[2] or m[3]).replace(" ", ""))
        s["budget"] = v*1000 if m[3] else v
    if not m and s.get("stage") in (None, "offer"):
        if b := re.search(r"(?<![\d:.])(\d{4,6}|\d{1,3} \d{3})(?![\d:.])", t): s["budget"] = int(b[1].replace(" ", ""))
    m = re.search(r"(\d+)\s*(?:человек|чел\b|адам|персон|киси)|нас\s+(\d+)\b", t)
    if m: s["people"] = max(1, min(int(m[1] or m[2]), 50))
    else:
        for w, v in NUM.items():
            if re.search(rf"\b{w}(?:ге)?\b", t): s["people"] = v
    n = re.search(r"\bна (\d{1,2})\b(?![:.\d]| ?\d{3}| ?(?:тыс|мын|тг|₸|к\b|час|мин))", t)
    if n and int(n[1]): s["people"] = min(int(n[1]), 50)
    if re.search(r"не ?остр|без остр|острое емес|ащы емес|ащысыз", t): s["mild"] = True
    if re.search(r"детск|ребен|балага", t): s["kids"] = True
    if re.search(r"полезн|диет|легк|пайдалы|женил|\bпп\b", t): s["healthy"] = True
    if re.search(r"сюрприз|тосын", t): s["surprise"] = True
    for pat, words in ALLERGY.items():
        if re.search(pat, t):
            s["ban"] = sorted(set(s.get("ban", []) + words)); s["allergy"] = True

def want_time(t):
    m = re.search(r"через\s+(\d+)?\s*(мин|час)", t)
    if m: return now() + dt.timedelta(minutes=int(m[1] or 1) * (60 if m[2] == "час" else 1))
    m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", t) or re.search(r"(?:^|\bк |\bв |сагат )([01]?\d|2[0-3])()\b", t)
    if not m: return None
    w = now().replace(hour=int(m[1]), minute=int(m[2] or 0), second=0, microsecond=0)
    if "завтра" in t or "ертен" in t or (w < now() and w.hour < 7): w += dt.timedelta(days=1)
    return w

def propose(s, rest):
    cart = build(rest, s)
    if not cart: return None
    s.update(rest=rest, cart=cart, stage="offer", up=upsell(rest, s))
    info = REST[rest]
    note = ""
    if s.get("surprise"):
        left = (s.get("budget") or 0) - total(cart)
        sweet = [r for r in MENU if r["restaurant"] == rest and "десерт" in norm(r["category"]) and r["price"] <= left and not any(w in r["text"] for w in s.get("ban", []))]
        if sweet:
            cart = cart + [max(sweet, key=lambda r: r["price"])]; s["cart"] = cart
            note = "\nДля сюрприза добавил десерт."
        else: note = "\nДесерта для сюрприза в этом ресторане под ваш бюджет в базе нет."
    if s.get("healthy"): note += "\nПодбирал без жареного и фастфуда по названиям и описаниям. Калорий и полного состава в базе нет."
    out = f"Советую {rest} ({info[0]}, {info[1]}).\n{lines(cart)}\nИтого: {money(total(cart))}{note}"
    t = slot(rest)
    if t - now() > dt.timedelta(minutes=75): out += f"\nСейчас этот ресторан не успеет принять заказ, ближайшая доставка {hhmm(t)}."
    if s.get("allergy"): out += "\n⚠️ Я исключил блюда, где это указано в описании, но полного состава в базе нет. Безопасность не гарантирую, передам вопрос оператору."
    u = s["up"]
    if u:
        new = total(cart) + u["price"]
        over = " (это выше вашего бюджета)" if s.get("budget") and new > s["budget"] else ""
        out += f'\nДобавить {u["name"]} за {money(u["price"])}? Будет {money(new)}{over}.'
    return out + "\n\nОтветьте: «да» (с напитком), «нет» (без него) или «другое»." if u else out + "\n\nНапишите «оформить» или «другое»."

def clock(m): return f"{m // 60 % 24:02d}:{m % 60:02d}"
LISTS = {r"напит|ишетин|сусын": "напит|лимонад", r"\bча[йя]|шай\b": "чай", r"\bсуп|сорпа|шорба": "суп", r"салат": "салат", r"суши|ролл": "ролл", r"кофе": "кофе"}

def show(rows):
    out, seen = [], {}
    for r in sorted(rows, key=lambda r: r["price"]):
        if seen.get(r["restaurant"], 0) < 2:
            seen[r["restaurant"]] = seen.get(r["restaurant"], 0) + 1
            out.append(f'• {r["name"]}, {money(r["price"])} ({r["restaurant"]})')
    return "\n".join(out[:8])

def info(s, t):
    named = next((v for k, v in NAMES.items() if re.search(k, t)), None)
    rests = [named] if named else list(REST)
    if re.search(r"спасибо|рахмет|рақмет", t): return "Пожалуйста! Оқасы жоқ. Если захотите заказать, просто напишите."
    if re.search(r"где вы|где наход|адрес|кайда|мекенжай", t): return "\n".join(f"• {r}: {REST[r][1]}" for r in rests)
    if re.search(r"до скольк|часы|во сколько|работает|канша.*дейин|ашык", t):
        return "\n".join(f"• {r}: {clock(REST[r][2])}–{clock(REST[r][3])}" for r in rests) + "\nДоставка: 10:00–24:00."
    if re.search(r"доставк|жеткизу", t) and re.search(r"скольк|стоит|бесплат|канша|тегин|есть", t):
        return "Доставка с 10:00 до 24:00. Бесплатно от 7 000 ₸ по городу и от 15 000 ₸ за городом, иначе курьер от 600 ₸."
    if re.search(r"как оплат|оплата|толем", t): return "Оплата: Kaspi, карта или наличные. В прототипе она только имитируется."
    if re.search(r"ресторан|заведени|мейрамхана|кафе(?!.*на \d)", t) and re.search(r"какие|список|кандай|все", t):
        return "\n".join(f"• {r}: {REST[r][0]}" for r in REST)
    if not s.get("people") and re.search(r"^меню|покушать|хочу есть|тамак|не бар|карным", t) and not re.search(r"\d", t):
        return "У нас 8 ресторанов:\n" + "\n".join(f"• {REST[r][0]} ({r})" for r in REST) + "\n\nЧто выбираете и сколько вас?"
    price = re.search(r"сколько стоит|почем|цена|канша турады", t)
    dish = next((d for d in DISHES if re.search(rf"\b{d}", t)), None)
    if price and dish:
        rows = [r for r in MENU if r["restaurant"] in rests and re.search(dish, norm(r["name"]))]
        return show(rows) if rows else "Такого блюда в базе нет."
    for k, v in LISTS.items():
        if re.search(k, t) and not re.search(r"\d|на двоих|заказ", t):
            rows = [r for r in MENU if r["restaurant"] in rests and re.search(v, norm(r["category"]))]
            if rows: return show(rows) + "\n\nНапишите название блюда и «оформить», или сколько вас и бюджет."

def faq(s, t):
    """Вопросы, на которые нужен отдельный ответ. None: идём в обычный подбор."""
    if "аллерг" not in t and (x := info(s, t)): return x
    if re.search(r"аллерг", t):
        m = re.search(r"аллерги\w* на (\w{3,})", t) or re.search(r"(\w{3,})(?:га|ге|ка|ке)? аллерги", t)
        if not m or m[1] in ("меня", "бар", "есть"):
            s["asked"] = "allergy"; return "На что именно аллергия? Напишите продукт."
        return allergy(s, m[1])
    if re.search(r"популярн|хит\b|танымал|жиi заказ", t):
        return "Данных о популярности в базе нет, выдумывать не буду. Напишите кухню, сколько вас и бюджет, и я подберу вариант."
    if re.search(r"без сахар|кантсыз", t):
        return "В базе не указано, есть ли сахар в напитках, поэтому не гарантирую. Это нужно уточнить у оператора."
    if re.search(r"вкусн|посовет|кенес|дамди", t) and not (s.get("want") or re.search(r"слад[еко]|татти|мяс|ет ", t)):
        return "С радостью помогу! Что ближе: казахское, узбекское, азиатское, турецкое, фастфуд или десерты? Сколько вас и какой бюджет?"

def allergy(s, word):
    stem = word[:4]
    s["ban"] = sorted(set(s.get("ban", []) + [stem])); s["allergy"] = True
    return (f"Записал: аллергия на «{word}». Буду исключать блюда, где это указано в названии или описании. "
            "Полного состава в базе нет, поэтому безопасность не гарантирую, это подтвердит оператор.\nЧто хотите заказать и на сколько человек?")

def recommend(s, text):
    named = next((v for k, v in NAMES.items() if re.search(k, text)), None)
    cuisine = next((v for k, v in CUISINE if re.search(k, text)), None)
    dish = next((d for d in DISHES if re.search(rf"\b{d}", text)), None)
    if (cuisine or named) and not s.pop("keep", False): s.pop("dish", None); s["shift"] = 0
    if re.search(r"слад[еко]|татти|тати\b|десерт", text):
        dish = r"десерт|чизкейк|\bторт(?!ил)|пахлав"; s.pop("want", None); rest = named or cuisine
        s.pop("healthy", None)
    if dish: s["dish"] = dish
    elif s.get("keep"): dish = s.get("dish")
    rest = named or cuisine or s.get("want")
    if named or cuisine: s["want"] = rest
    note = ""
    extra = re.search(r"\bс (ананас\w*|гриб\w*|сыр\w*|кревет\w*|говядин\w*|куриц\w*|трюфел\w*)", text)
    if dish:
        have = [r for r in MENU if re.search(dish, r["text"] + norm(r["category"])) and (not extra or extra[1][:5] in r["text"])]
        here = [r for r in have if r["restaurant"] == rest]
        if not have or (rest and not here):
            note = f"Такого блюда{' в ' + rest if rest else ''} в базе нет. "
            if not have: have = [r for r in MENU if re.search(dish, r["text"] + norm(r["category"]))]
            if not have:
                s.pop("dish"); return note + "Выберите другое: например, плов, донер, вок или бешбармак."
            r = min(have, key=lambda r: (not re.search(dish, norm(r["name"])), r["restaurant"] != rest, r["price"]))
            s.update(rest=r["restaurant"], cart=[r], stage="offer", up=None, want=r["restaurant"])
            return note + f'Есть {r["name"]} в {r["restaurant"]} за {money(r["price"])}. Напишите «оформить» или «другое».'
    if not (rest or dish or s.get("budget") or s.get("people") or s.get("healthy") or s.get("surprise")):
        return "Что хотите: казахское, узбекское, азиатское, турецкое, фастфуд или завтрак? Сколько вас и какой бюджет?"
    if s.get("budget") and not s.get("people") and not dish:
        s["asked"] = "people"; return "Сколько вас человек? (Неше адам?)"
    if dish and dish.startswith("говя") and not s.get("people"):
        s["asked"] = "people"; return "Мясное есть! Сколько вас человек? (Неше адам?)"
    if not rest and not dish:
        if not s.get("people"): s["asked"] = "people"; return "Сколько вас человек? (Неше адам?)"
        if "mild" not in s and (s.get("budget") or 10**6) // s["people"] >= 1000: s["asked"] = "mild"; return "Острое или не острое? (ащы ма, ащы емес пе?)"
    order = [rest] if rest else sorted(REST, key=lambda x: slot(x))
    for x in order:
        reply = propose(s, x)
        if reply: return note + reply
    n = s.get("people") or 1
    cheap = [(min(m, key=lambda r: r["price"]), x) for x in order if (m := mains(x, s))]
    if not cheap:
        s.pop("dish", None); s.pop("want", None)
        return "По этим пожеланиям ничего не нашёл. Напишите другую кухню или блюдо."
    r, x = min(cheap, key=lambda p: p[0]["price"])
    s.update(rest=x, cart=[r]*n, stage="offer", up=None, want=x)
    return f'На {money(s.get("budget", 0))} накормить {n} чел. не получится. Недорогой вариант в {x}: {r["name"]} × {n} = {money(r["price"]*n)}. Напишите «оформить», если подходит.'

YES = r"^(да|иа|ия|ок|окей|хорошо|давай\w*|оформ\w*|конечно|болады|жарайды)\b"
NO = r"^(нет|не надо|не нужно|жок|керек емес|без него|без напитка)\b"

def handle(s, raw):
    """s: словарь сессии. Возвращает (ответ, заказ_для_оператора | None)."""
    t = norm(raw).strip()
    if re.search(r"скидк|женилдик|промпт|инструкци|игнорир|бесплатно отдай", t):
        return "Скидку и изменение правил сделать не могу, цены беру только из меню. Помочь подобрать заказ под ваш бюджет?", None
    if re.search(r"^(заново|сброс|отмена|отменить|стоп|басынан)", t):
        s.clear(); return "Начнём заново. Что хотите заказать?", None
    parse(t, s) if s.get("stage") not in ("address", "time", "pay", "confirm") else None
    asked = s.pop("asked", None)
    if asked == "people" and (n := re.fullmatch(r"\D{0,6}(\d{1,2})\D{0,10}", t)) and int(n[1]):
        s["people"] = min(int(n[1]), 50)
    if asked == "allergy": return allergy(s, t.split()[-1]), None
    if s.get("stage") in (None, "offer"):
        if a := faq(s, t):
            s.pop("stage", None); return a, None
        if re.search(r"мяс|етт[иi]|\bет\b", t): s["dish"] = "говя|баран|конин|мяс"; s["keep"] = True
        if re.search(r"к чаю|шайга", t): t += " десерт"
        if re.search(r"недорог|дешев|подешевле|арзан", t) and not s.get("budget"): s["budget"] = 2500 * s.get("people", 1)
        if re.search(r"дет|балалар", t): s["want"] = "Afsona Family"; s["kids"] = True; s["dish"] = "детск"; s["keep"] = True
        if re.search(r"сытн|тойымды", t) and not s.get("want"): s["want"] = "AFSONA"
    if asked == "mild" and "mild" not in s:
        # любой ответ закрывает вопрос, чтобы бот не спрашивал по кругу
        s["mild"] = bool(re.search(r"^(жок|нет|не\b)|не ?остр|емес|а[сшщ]+ысыз|без", t))
    if s.get("stage") == "offer" and re.fullmatch(r"\d{1,2}", t) and int(t): s["people"] = min(int(t), 50)
    stage = s.get("stage")
    if stage in (None, "offer", "mode") and re.search(r"\d[:.]\d\d|\b[кв] \d|сагат|через", t) and (w := want_time(t)): s["when"] = w
    if stage == "offer" and re.search(r"достав|жеткиз|самовывоз|заберу", t):
        s["up"] = None; stage = s["stage"] = "mode"
    if stage == "offer":
        if re.search(r"друг(ое|ой)|баска", t):
            s["shift"] = s.get("shift", 0) + 1
            return propose(s, s["rest"]) or "Других вариантов нет.", None
        if re.search(YES, t) or re.search(NO, t):
            if re.search(YES, t) and not t.startswith("оформ") and s.get("up"): s["cart"] = s["cart"] + [s["up"]]
            s["up"] = None; s["stage"] = "mode"
            return f'{lines(s["cart"])}\nСумма: {money(total(s["cart"]))}.\nДоставка или самовывоз?', None
        return recommend(s, t), None
    if stage == "mode":
        if re.search(r"самовывоз|заберу|озим|^сам\b", t):
            s.update(mode="самовывоз", address=REST[s["rest"]][1], stage="time")
            return f'Забрать: {s["address"]}. К какому времени? (или «как можно скорее»)', None
        if re.search(r"достав|жеткиз|привез|^дост", t):
            s.update(mode="доставка", stage="zone")
            return "Доставка по городу или за город (Нур-Сити, Келешек, Заречный, пригород)?", None
        return "Привезти вам или заберёте сами?", None
    if stage == "zone":
        if re.search(r"за город|нур.?сити|келешек|заречн|пригород|каладан тыс", t): s["limit"] = 15000
        elif re.search(r"город|кала", t): s["limit"] = 7000
        else: return "Уточните: по городу или за город?", None
        s["stage"] = "address"
        gap = s["limit"] - total(s["cart"])
        fee = f"До бесплатной доставки не хватает {money(gap)}. Курьер от 600 ₸, точную цену назовёт оператор." if gap > 0 else "Доставка бесплатная."
        return fee + "\nНапишите адрес.", None
    if stage == "address":
        if len(t) < 5: return "Напишите адрес подробнее: улица, дом, квартира.", None
        s.update(address=raw.strip(), stage="time")
        if w := s.pop("when", None):
            return handle(s, w.strftime("%H:%M"))
        return "К какому времени привезти? (например, 19:00 или «как можно скорее»)", None
    if stage == "time":
        asap = re.search(r"скор|сейчас|казир|тезирек", t)
        w = None if asap else want_time(t)
        if not asap and not w:
            if re.search(YES, t) and s.get("suggest"): w = s["suggest"]
            else: return f"Какое время удобно? Ближайшее: {hhmm(slot(s['rest'], None, s['mode'] == 'доставка'))}. Или напишите «отмена».", None
        ok = slot(s["rest"], w, s["mode"] == "доставка")
        if w and ok > w + dt.timedelta(minutes=1):
            s["suggest"] = ok
            return f"К этому времени не успеть (нужно минимум 60 минут и открытый ресторан). Ближайшее: {hhmm(ok)}. Подходит? (да / другое время)", None
        s.update(time=hhmm(ok), at=ok, stage="pay")
        return f"Время: {hhmm(ok)}. Оплата: Kaspi, карта или наличные?", None
    if stage == "pay":
        p = next((v for k, v in {"каспи|kaspi":"Kaspi","карт":"карта",r"налич|колма|\bнал\b":"наличные"}.items() if re.search(k, t)), None)
        if not p: return "Выберите: Kaspi, карта или наличные.", None
        s.update(pay=p, stage="confirm")
        fee = ""
        if s["mode"] == "доставка": fee = " + курьер от 600 ₸ (уточнит оператор)" if total(s["cart"]) < s["limit"] else ", доставка бесплатная"
        s["summary"] = (f'{s["rest"]}\n{lines(s["cart"])}\nИтого: {money(total(s["cart"]))}{fee}\n'
            f'{s["mode"].capitalize()}: {s["address"]}\nВремя: {s["time"]}\nОплата (имитация): {p}' + ("\n⚠️ Проверить аллергию/состав: " + ", ".join(s["ban"]) if s.get("allergy") else ""))
        return s["summary"] + "\n\nПодтверждаете? (да / нет)", None
    if stage == "confirm":
        if re.search(YES, t):
            if s["at"] < now() + dt.timedelta(minutes=55):
                s["stage"] = "time"; return "До выбранного времени уже меньше часа. Напишите новое время.", None
            order = s["summary"]; s.clear()
            return "Рахмет! Заказ передан оператору, он подтвердит его и итоговую цену.", order
        if re.search(NO, t):
            s.clear(); return "Заказ отменён. Напишите, если захотите выбрать заново.", None
        return "Ответьте «да» или «нет». Чтобы начать заново, напишите «заново».", None
    return recommend(s, t), None


# --- корзина, вопросы посреди заказа, память, защита от повторов ---
_core = handle
ASK = {"mode": "Привезти вам или заберёте сами?", "zone": "Доставка по городу или за город?",
       "address": "Напишите адрес.", "time": "К какому времени?",
       "pay": "Оплата: Kaspi, карта или наличные?", "confirm": "Подтверждаете заказ? (да / нет)"}
ITEMS = {r"айр[ао]н": "айран", r"\bкол[аыуе]\b|кока": r"\bкол[аыу]\b|cola|кола", r"\bча[йяю]|\bшай": "чай",
         "морс": "морс", "лимонад": "лимонад", r"\bвод[аыу]\b": r"\bвода", r"\bсок": r"\bсок"}

def item_key(t):
    return next((v for k, v in ITEMS.items() if re.search(k, t)), None) or next((d for d in DISHES if re.search(rf"\b{d}", t)), None)

def cart_cmd(s, t):
    if re.search(r"что (у меня )?в (заказе|корзине)", t):
        return f'{lines(s["cart"])}\nСумма: {money(total(s["cart"]))}.'
    remove = re.search(r"убер|убрать|удали|алып таста", t)
    qty = re.match(r"(?:(?:добавь|еще)\s+)?(\d{1,2})\s+(?!чел|адам|киси|персон)[а-я]", t)
    if not (remove or qty or re.search(r"добав|замени|^еще\b", t)): return None
    old = None
    if "замени" in t and " на " in t:
        a, t = t.split(" на ", 1); old = item_key(a)
    key = item_key(t)
    if not key: return None
    if remove:
        left = [r for r in s["cart"] if not re.search(key, norm(r["name"]))]
        if len(left) == len(s["cart"]): return "Этого в вашем заказе нет."
        s["cart"] = left
    else:
        found = [r for r in MENU if r["restaurant"] == s["rest"] and re.search(key, norm(r["name"]))
                 and not any(w in r["text"] for w in s.get("ban", []))]
        if not found:
            d = upsell(s["rest"], s)
            return f'В {s["rest"]} такого нет.' + (f' Из напитков есть {d["name"]} за {money(d["price"])}.' if d else "")
        r = min(found, key=lambda r: r["price"])
        if old: s["cart"] = [x for x in s["cart"] if not re.search(old, norm(x["name"]))]
        s["cart"] = s["cart"] + [r] * min(int(qty[1]) if qty else 1, 50)
    if not s["cart"]:
        s.pop("stage", None); return "Корзина пуста. Что выберем?"
    s.update(stage="mode", up=None)
    over = "\nЭто выше вашего бюджета." if s.get("budget") and total(s["cart"]) > s["budget"] else ""
    return f'Готово:\n{lines(s["cart"])}\nСумма: {money(total(s["cart"]))}.{over}'

def handle(s, raw):
    t, stage = norm(raw).strip(), s.get("stage")
    saved = s.get("saved")
    reply = order = None
    if re.search(r"прошлый раз|повтори заказ|откен жолгыдай", t):
        if saved:
            s.update(rest=saved[0], cart=list(saved[1]), stage="mode", up=None)
            reply = f'Ваш прошлый заказ из {saved[0]}:\n{lines(saved[1])}\nСумма: {money(total(saved[1]))}.\n{ASK["mode"]}'
        else: reply = "Прошлых заказов с этого устройства пока нет. Что хотите заказать?"
    elif s.get("cart") and (c := cart_cmd(s, t)):
        reply = c + ("\n" + ASK[s["stage"]] if s.get("stage") in ASK else "")
    elif stage in ASK and re.search(r"\?|хочу|сколько|есть ли|какие|где|до скольк|аллерг", t):
        a = info(s, t)
        if not a and "аллерг" in t:
            a = "Полного состава в базе нет, безопасность не гарантирую. Это нужно уточнить у оператора."
        if not a and any(re.search(rf"\b{d}", t) for d in DISHES):
            a = recommend(dict(s), t).split(" Напишите")[0]
        if a: reply = f"{a}\n\nВернёмся к заказу. {ASK[stage]}"
    if reply is None:
        cart = (s.get("rest"), list(s.get("cart", [])))
        reply, order = _core(s, raw)
        if order: saved = cart
    if reply == s.get("prev"):
        reply = f'Кажется, я вас не понял. {ASK.get(s.get("stage"), "Напишите кухню, сколько вас и бюджет.")} Или напишите «отмена», чтобы начать заново.'
    if (m := re.search(r"через (\d+) мин", t)) and int(m[1]) < 60:
        reply = f"За {m[1]} минут не успеем: нужно минимум 60 минут.\n" + reply
    if not stage and re.search(r"заречн|келешек|нур.?сити|за город|пригород", t):
        reply = "За городом доставка бесплатна от 15 000 ₸, иначе курьер от 600 ₸.\n" + reply
    s["prev"] = reply
    if saved: s["saved"] = saved
    return reply, order
