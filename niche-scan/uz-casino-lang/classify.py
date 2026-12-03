import json,re,sys,collections
d=json.load(open(sys.argv[1]))
BR=set("pin up pinup pin-up pinco pinko 1win 1 win olymp olimp mostbet мостбет like winwin fairpari fair pari vavada melbet мелбет onlybets uzum 888starz coldbet plinko olybet 1xbet париматч parimatch пин ап пинко олимп 1вин вин win brevini.su chicken road горила горилла gorilla jvspin betwinner linebet bet 888 vulkan вулкан azino азино 777 joycasino джойказино riobet риобет cat кэт pokerdom покердом покер дом starda фреш fresh izzi rox rox play fortune tiger gates olympus sweet bonanza dog house book ra crazy time lucky jet luckyjet jetx mines aviatrix zeus".split())
NOISE=re.compile(r"\bчат\b|\bchat\b|🇳🇱|zonder|batumi|hotel|casino kino|peru|paga|es confiable|russia|порно|секс|sex|porn|🇩🇪|🇫🇷|🇦🇺|🇬🇧|🇨🇦|🇳🇿|\.vip|\.biz|\.online|\.best|\.ltd|\.com|ohne|en ligne|boni|arne slot|aviator kino|white label|видеочат|omegle|рулетка видео|roulette chat|rulet chat")
UZC=re.compile(r"[ўқғҳ]|\b(учун|ўйин|ойин|пул|ютиш|қандай)\b")
UZL=re.compile(r"(o'|o‘|oʻ|g'|g‘)|\b(kazino|kazinolar|oyin|oyini|oyinlar|oyunlari|oyinlari|o'yin\w*|yutish|yutuq|pul|uchun|qanday|bepul|kirish|yuklab|olish|onlayn|ishlash|tikish|stavka|slotlar|ruletka|o'ynash|ro'yxat\w*|haqida|bonuslar|eng|yaxshi|qilish|nima|uzb|o'zbek\w*|ozbek\w*|telefon|tekin|sayt)\b")
RUT=re.compile(r"\b(skachat|igrat|zerkalo|kak|besplatno|igry|igri|igra|onlain|vhod|oficialnyj|na|dengi)\b")
EN=re.compile(r"\b(casino|casinos|online|bonus|game|games|slot|slots|login|download|app|apk|free|live|demo|play|real|money|official|site|crypto|no deposit|deposit|register|registration|review|best|top|codes?|promo|poker|roulette|aviator|bet|spin|spins|jackpot|vip|mobile|android|ios|withdrawal|signup|sign|legit|legal|safe|helpline|contact|number|customer|care|tricks?|affiliate|programs?|krypto|crypto|cripto|bitcoin|how|what|is|fishing|ice)\b")
TR=re.compile(r"[şğıçö]|\baz\b|azerbaycan|azerbaijan|\btr\b|siteleri|qeydiyyat|giriş|oyna|bedava|yükle|indir")
def cls(k):
    if NOISE.search(k): return "мусор"
    if re.fullmatch(r"(рулетка|ruletka)",k): return "рулетка без уточнения"
    if k=="casino": return "en"
    if re.search("[а-яё]",k):
        return "uz кириллица" if UZC.search(k) else "ru"
    if TR.search(k): return "az/tr"
    toks=re.findall(r"[a-z0-9'‘ʻ.\-]+",k)
    rest=[t for t in toks if t not in BR and t not in ("casino",)]
    if UZL.search(k): return "uz латиница"
    if RUT.search(k): return "ru транслит"
    rest=[t for t in rest if t not in ("uzbekistan","uzbekiston","uz")]
    if EN.search(" ".join(rest)): return "en"
    return "бренд + casino"
c=collections.defaultdict(lambda:[0,0,[]])
for x in d:
    g=cls(x['keyword']); c[g][0]+=x['volume']; c[g][1]+=1; c[g][2].append((x['volume'],x['keyword']))
tot=sum(v[0] for v in c.values()); clean=sum(v[0] for g,v in c.items() if g not in("мусор","рулетка без уточнения"))
print("всего",tot,"чистых",clean)
for g,v in sorted(c.items(),key=lambda i:-i[1][0]):
    print(f"{g:26} {v[0]:7} {v[1]:5} {100*v[0]/clean:5.1f}%  ", "; ".join(f"{k} ({n})" for n,k in v[2][:5]))
if len(sys.argv)>2:
    for n,k in c[sys.argv[2]][2][:int(sys.argv[3])]: print(n,k)
