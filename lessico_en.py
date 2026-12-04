"""Come si pronunciano le parole inglesi di uso comune: la voce italiana le leggerebbe "all'italiana".
Si scrive la pronuncia con le lettere italiane (gli accenti guidano la sillaba forte). Si applica solo al parlato."""
import re

L = {
    # tecnologia e computer
    "app": "àpp", "e-mail": "imèil", "email": "imèil", "mail": "mèil", "link": "link", "chat": "ciàt", "file": "fàil", "folder": "fòlder",
    "screenshot": "scrìnscot", "software": "sòftuer", "hardware": "àrduer", "laptop": "làptop", "mouse": "màus", "keyboard": "chìbord",
    "touchscreen": "tàccscrin", "touch": "tàcc", "router": "ràuter", "server": "sèrver", "cloud": "clàud", "login": "lòghin", "logout": "logàut",
    "password": "pàssuord", "username": "iùzernèim", "account": "accàunt", "update": "apdèit", "upgrade": "apgrèid", "install": "instòl",
    "reset": "risèt", "reboot": "ribùt", "restart": "ristàrt", "setup": "sètap", "setting": "sèting", "settings": "sètings", "feedback": "fìdbec",
    "screen": "scrin", "template": "tèmplet", "layout": "lèiaut", "pixel": "pìxel", "slide": "slàid", "hacker": "hàcker", "privacy": "pràivasi",
    "cookie": "cùchi", "spam": "spèm", "phishing": "fìscing", "malware": "mèluer", "firewall": "fàiruol", "hotspot": "hotspòt", "roaming": "ròuming",
    "wireless": "uàirles", "browser": "bràuser", "online": "onlàin", "offline": "offlàin", "streaming": "strìming", "podcast": "pòdcast",
    "webinar": "uèbinar", "database": "dèitabeis", "dashboard": "dàscbord", "widget": "uìgiet", "bug": "bag", "debug": "dibàg", "code": "coud",
    "tablet": "tàblet", "smart tv": "smart ti vu", "smart home": "smart hòum", "smart working": "smart uòrking", "home": "hòum", "homepage": "hòumpeig",
    "blog": "blog", "web": "ueb", "website": "uèbsait", "wifi": "uàifai", "wi-fi": "uàifai", "bluetooth": "blùtuf", "hard disk": "hard disc",
    "pen drive": "pen dràiv", "pendrive": "pendràiv", "sync": "sinc", "tag": "tèg", "plugin": "plàghin", "open source": "òpen sors",
    # marchi e servizi
    "iphone": "àifon", "ipad": "àipad", "android": "àndroid", "apple": "èpol", "microsoft": "màicrosoft", "samsung": "sàmsung", "tesla": "tèsla",
    "disney": "dìzni", "tiktok": "tìc toc", "telegram": "tèlegram", "twitter": "tuìter", "linkedin": "linchedìn", "skype": "skàip", "teams": "tims",
    "slack": "slèc", "dropbox": "dròpbox", "onedrive": "uàn dràiv", "icloud": "ài clàud", "alexa": "alèxa", "siri": "sìri", "openai": "òpen ài",
    "claude": "clod", "anthropic": "antròpic", "cohere": "coìr", "mistral": "mistràl", "groq": "grok", "openrouter": "òpen ràuter", "python": "pàiton",
    "linux": "lìnux", "macos": "mac o es", "chrome": "crom", "firefox": "fàirfox", "uber": "ùber", "paypal": "pèipal", "airbnb": "èr bi en bi",
    "booking": "bùking", "kindle": "chìndol", "alexa": "alèxa", "waze": "uèis", "tinder": "tìnder", "snapchat": "snèpciat", "pinterest": "pìnterest",
    "reddit": "rèddit", "twitch": "tuìc", "playstation": "plèistèscion", "xbox": "èxbox", "nintendo": "nintèndo", "fitbit": "fìtbit", "garmin": "gàrmin",
    "ikea": "ichèa", "nike": "nàichi", "adidas": "adìdas", "mcdonald's": "macdònalds", "starbucks": "stàrbaks", "coca cola": "còca còla",
    # lavoro
    "team": "tim", "meeting": "mìting", "manager": "mènager", "business": "bìsnes", "marketing": "màrketing", "brand": "brend", "budget": "bàget",
    "report": "ripòrt", "deadline": "dèdlain", "follow-up": "fòlo àp", "brainstorming": "brènstorming", "workshop": "uòrkscioppe",
    "call": "col", "conference call": "cònferens col", "freelance": "frìlans", "startup": "startàp", "leader": "lìder", "leadership": "lìdership",
    "remote": "rimòut", "full time": "ful taim", "part time": "part taim", "know how": "nòu hau", "performance": "perfòrmans", "partner": "pàrtner",
    "sponsor": "spònsor", "customer": "càstomer", "target": "tàrget", "trend": "trend", "benchmark": "bèncimarc", "kpi": "chi pi ài", "ceo": "si i o",
    "coach": "coc", "coaching": "cociing", "stress": "strès", "burnout": "bernàut", "mood": "mud", "feeling": "fìling", "lifestyle": "làifstail",
    "wellness": "uèlnes", "mindfulness": "màindfulnes", "beauty": "biùti", "design": "dizàin", "designer": "dizàiner", "supervisor": "supervàizor",
    "briefing": "brìfing", "lunch": "lanc", "break": "breic", "coffee break": "cofi breic", "weekend": "uìkend", "week end": "uìkend",
    # vita quotidiana
    "shopping": "scòping", "sandwich": "sàndvic", "hamburger": "àmburger", "hot dog": "hot dòg", "ketchup": "chètciap", "brunch": "branc",
    "cocktail": "còcktèil", "whisky": "uìschi", "drink": "drink", "snack": "snèc", "fast food": "fast fud", "delivery": "delìveri", "take away": "tèic auèi",
    "fitness": "fìtnes", "jogging": "gioghin", "running": "ràning", "workout": "uòrkaut", "training": "trèining", "personal trainer": "pèrsonal trèiner",
    "relax": "rilèx", "look": "luc", "outfit": "àutfit", "jeans": "gins", "t-shirt": "ti scèrt", "sneakers": "snìchers", "outlet": "àutlet",
    "black friday": "blèc fràidei", "cashback": "càscbec", "gift card": "ghìft card", "coupon": "cùpon", "voucher": "vàucer", "checkout": "cècaut",
    "ticket": "tìchet", "check-in": "cècchin", "check in": "cècchin", "boarding pass": "bòrding pas", "gate": "ghèit", "low cost": "lòu cost",
    "resort": "rizòrt", "lounge": "làunge", "parking": "pàrking", "car sharing": "car scèring", "self service": "self sèrvis", "baby sitter": "bèbi sìtter",
    "babysitter": "bèbi sìtter", "boss": "bos", "hobby": "hòbbi", "party": "pàrti", "baby": "bèbi", "boy scout": "boi scàut", "gadget": "gàgget",
    "spray": "sprèi", "mixer": "mìxer", "toast": "tost", "muffin": "màffin", "cheesecake": "ciìzcheik", "pancake": "pànchèik", "cookies": "cùchis",
    "smoothie": "smùzi", "burger": "bèrger", "chips": "cips", "bacon": "bèicon", "pudding": "pùding", "cheeseburger": "ciìzbèrger",
    # social e cultura
    "social": "sòscial", "follower": "fòlouer", "hashtag": "èsctag", "influencer": "ìnfluenser", "selfie": "sèlfi", "emoji": "imòggi", "gif": "gif",
    "meme": "mim", "fake": "fèik", "fake news": "fèik niùs", "news": "niùs", "wow": "uau", "bye": "bài", "thanks": "tènks", "please": "plìz",
    "sorry": "sòri", "yes": "iès", "cool": "cul", "nice": "nàis", "happy birthday": "èppi bèrzdei", "good morning": "gud mòrning", "good night": "gud nàit",
    "merry christmas": "mèri crìsmas", "happy new year": "èppi niù iar", "bestseller": "bestsèller", "best seller": "best sèller", "thriller": "trìller",
    "horror": "hòrror", "fantasy": "fèntasi", "sci-fi": "sài fài", "show": "scio", "talent show": "tèlent scio", "reality": "riàlity", "reality show": "riàlity scio",
    "sitcom": "sìtcom", "spoiler": "spòiler", "trailer": "trèiler", "sequel": "sìcuel", "cast": "cast", "casting": "càsting", "backstage": "bècstèig",
    # musica
    "hip hop": "ip op", "rap": "rep", "jazz": "gèz", "blues": "blus", "reggae": "règghei", "heavy metal": "hèvi mètal", "metal": "mètal", "folk": "fòuc",
    "indie": "ìndi", "single": "sìngol", "remix": "rimìx", "dj": "dì gèi", "tour": "tur", "band": "bend", "cover": "càver", "hit": "hit", "live": "làiv",
    "unplugged": "anplàgd", "soundtrack": "sàundtrec", "country": "càntri", "soul": "sòul", "funk": "fank", "punk": "pank", "techno": "tècno", "dance": "dans",
    # sport
    "football": "fùtbol", "rugby": "ràgbi", "playoff": "plèiof", "ranking": "rènking", "premier league": "prèmier lig", "champions league": "ciàmpions lig",
    "nba": "en bi ài", "nfl": "en ef èl", "motogp": "moto gi pi", "pit stop": "pit stòp", "pole position": "pol posìscion", "fair play": "fer plèi",
    "match": "mac", "goal": "gol", "fan": "fen", "bodybuilding": "bòdibilding", "crossfit": "crossfìt", "skateboard": "scèitbord", "surf": "serf", "snowboard": "snòubord",
    "trekking": "trècking", "wellness center": "uèlnes sènter", "personal": "pèrsonal", "sprint": "sprint", "record": "rècord", "step": "step", "stretching": "strècing",
    # parole molto comuni
    "okay": "okèi", "ok": "okèi", "hello": "hellò", "love": "lav", "night": "nàit", "girl": "gherl", "boyfriend": "boifrènd", "girlfriend": "ghèrlfrènd",
    "lifestyle blogger": "làifstail blògger", "blogger": "blògger", "vlog": "vlog", "vlogger": "vlògger", "gamer": "ghèimer", "gaming": "ghèiming",
    "player": "plèier", "game": "ghèim", "game over": "ghèim òuver", "level": "lèvel", "boss fight": "bos fàit", "streamer": "strìmer", "premium": "prèmium",
    "free": "fri", "pro": "pro", "light": "làit", "plus": "plas", "max": "mas", "mini": "mini", "smart": "smart", "high tech": "hài tec", "hi-fi": "hài fài",
}
_CHIAVI = sorted((k for k in L), key=len, reverse=True)
_RX = re.compile(r"(?<![\w'-])(" + "|".join(re.escape(k) for k in _CHIAVI) + r")(s?)(?![\w-])", re.I)


def applica(t):
    def sost(m):
        k = m.group(1).lower()
        if k in L:
            return L[k] + (m.group(2) if m.group(2) and not k.endswith("s") and False else "")
        return m.group(0)
    return _RX.sub(sost, t)
