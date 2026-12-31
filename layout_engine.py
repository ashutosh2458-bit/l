"""Layout engine: runs in the browser through Pyodide (Python compiled to WebAssembly).
Every integer seed produces a different, valid website layout -> effectively infinite layouts."""
import colorsys
import html as _html
import json
import math
import random
import re
from collections import Counter
from html.parser import HTMLParser

MOODS = {
    "any": dict(dark=None, radius=(4, 28), fonts=None),
    "clean": dict(dark=False, radius=(6, 14), fonts=[1, 2]),
    "bold": dict(dark=True, radius=(0, 8), fonts=[4, 2]),
    "elegant": dict(dark=False, radius=(0, 6), fonts=[0]),
    "playful": dict(dark=None, radius=(18, 32), fonts=[1, 3]),
}
HEADING_FONTS = [
    "Georgia, 'Times New Roman', serif",
    "'Trebuchet MS', 'Segoe UI', sans-serif",
    "system-ui, -apple-system, 'Segoe UI', sans-serif",
    "'Courier New', ui-monospace, monospace",
    "Impact, 'Arial Narrow Bold', sans-serif",
]
PREFIX = ["Nova", "Lumi", "Terra", "Pixel", "Aero", "Verd", "Orbit", "Kine", "Mono", "Flux", "Atlas", "Zen"]
SUFFIX = ["ly", "ware", "hub", "forge", "scape", "labs", "wise", "ify", "base", "craft"]
HEADLINES = [
    "{t}, made simple", "Better {t} starts here", "The calmer way to run {t}",
    "{t} that works while you sleep", "Build your {t} in minutes", "Meet the new standard for {t}",
]
SUBS = [
    "Everything you need in one place, without the clutter.",
    "Trusted by thousands of teams who want results, not setup.",
    "Start free today and scale whenever you are ready.",
]
FEATURES = [
    ("⚡", "Fast by default", "Pages load quickly on every device and connection."),
    ("🔒", "Secure", "Your data stays protected with sensible defaults."),
    ("🎯", "Focused", "Only the tools you actually use, nothing in the way."),
    ("🔧", "Flexible", "Adapt every part to match how you work."),
    ("📈", "Insightful", "Clear reports that show what is working."),
    ("🤝", "Collaborative", "Invite your team and work together in real time."),
    ("🌍", "Global", "Reach customers anywhere with built-in localization."),
    ("💬", "Supportive", "Real people answer when you need help."),
]
QUOTES = [
    ("It cut our setup time in half.", "Priya S., Founder"),
    ("Finally a tool the whole team uses.", "Marcus L., Operations"),
    ("Simple, quick, and reliable.", "Aiko T., Designer"),
]


def _palette(r, dark, L=None):
    L = L or {}
    h = r.randint(0, 359)
    if dark is None:
        dark = r.random() < 0.4
    off = r.choice([30, 150, 180, 210])
    h = L.get("hue", h)  # learned values replace the random ones, but the random draws above still happen
    dark = L.get("dark", dark)
    h2 = L.get("hue2", (h + off) % 360)
    s = L.get("sat")
    if dark:
        sd = s or 80
        return dict(bg=f"hsl({h},30%,8%)", surface=f"hsl({h},25%,14%)", text=f"hsl({h},20%,94%)",
                    muted=f"hsl({h},12%,66%)", a=f"hsl({h},{sd}%,62%)", b=f"hsl({h2},{sd}%,62%)",
                    on_a=f"hsl({h},40%,8%)", line=f"hsl({h},20%,22%)")
    la = 34 if ("hue" in L and 40 <= h <= 100) else 40  # yellows need to be darker to keep white text readable
    return dict(bg=f"hsl({h},40%,97%)", surface="#ffffff", text=f"hsl({h},40%,12%)",
                muted=f"hsl({h},12%,38%)", a=f"hsl({h},{s or 72}%,{la}%)", b=f"hsl({h2},{(s + 6) if s else 78}%,52%)",
                on_a="#ffffff", line=f"hsl({h},25%,86%)")


def _gallery(r):
    cells = "".join(f'<div class="tile t{r.randint(1, 3)}" style="--k:{r.randint(0, 360)}"></div>' for _ in range(r.choice([6, 8, 9])))
    return f'<section class="sec"><div class="wrap"><h2>Recent work</h2><div class="gal">{cells}</div></div></section>'


def _testimonials(r):
    q = "".join(f'<blockquote class="card"><p>{a}</p><footer>{b}</footer></blockquote>' for a, b in r.sample(QUOTES, r.choice([2, 3])))
    return f'<section class="sec"><div class="wrap"><h2>What customers say</h2><div class="grid q">{q}</div></div></section>'


def _pricing(r):
    tiers = [("Starter", "$0", ["1 project", "Community help"]), ("Pro", "$19", ["Unlimited projects", "Priority support", "Analytics"]),
             ("Team", "$49", ["Everything in Pro", "Roles and permissions", "Shared workspace"])]
    hot = r.randint(0, 2)
    cards = "".join(
        f'<article class="card price{" hot" if i == hot else ""}"><h3>{n}</h3><p class="amt">{p}<small>/mo</small></p>'
        f'<ul>{"".join(f"<li>{x}</li>" for x in f)}</ul><a class="btn{"" if i == hot else " ghost"}" href="#contact">Choose {n}</a></article>'
        for i, (n, p, f) in enumerate(tiers))
    return f'<section class="sec" id="pricing"><div class="wrap"><h2>Simple pricing</h2><div class="grid p3">{cards}</div></div></section>'


def _css(r, p, mood, js, L=None):
    L = L or {}
    lo, hi = mood["radius"]
    rad = r.randint(lo, hi)
    rad = L.get("radius", rad)
    width = r.choice([1040, 1120, 1200])
    width = L.get("width", width)
    pad = r.choice([64, 88, 112])
    if mood["fonts"] is not None:
        hf = HEADING_FONTS[r.choice(mood["fonts"])]
    else:
        hf = r.choice(HEADING_FONTS)
    hf = L.get("font", hf)
    hero_bg = r.choice([
        f"linear-gradient(135deg,{p['a']},{p['b']})",
        f"radial-gradient(circle at 80% 0%,{p['b']}33,transparent 55%),{p['bg']}",
        p["surface"]])
    hero_on_grad = hero_bg.startswith("linear")
    hero_text = p["on_a"] if hero_on_grad else p["text"]
    css = f""":root{{--bg:{p['bg']};--surface:{p['surface']};--text:{p['text']};--muted:{p['muted']};--a:{p['a']};--b:{p['b']};--on-a:{p['on_a']};--line:{p['line']};--r:{rad}px;--w:{width}px;--pad:{pad}px}}
*{{box-sizing:border-box;margin:0}}
body{{background:var(--bg);color:var(--text);font:16px/1.6 system-ui,-apple-system,'Segoe UI',sans-serif}}
h1,h2,h3,.brand{{font-family:{hf};line-height:1.15}}
.wrap{{max-width:var(--w);margin:auto;padding:0 24px}}
a{{color:inherit}}
:focus-visible{{outline:3px solid var(--b);outline-offset:3px}}
.btn{{display:inline-block;padding:12px 22px;border-radius:var(--r);background:var(--a);color:var(--on-a);text-decoration:none;font-weight:600;border:2px solid var(--a)}}
.btn.ghost{{background:transparent;color:inherit;border-color:currentColor}}
.btn.alt{{background:var(--bg);color:var(--text);border-color:var(--bg)}}
.btn.small{{padding:8px 16px}}
.row{{display:flex;gap:12px;flex-wrap:wrap;margin-top:28px}}
.nav{{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line)}}
.nav-in{{display:flex;align-items:center;justify-content:space-between;min-height:68px;gap:16px}}
.nav-center .nav-in{{flex-direction:column;padding-top:10px;padding-bottom:10px}}
.brand{{font-size:1.4rem;font-weight:700;text-decoration:none}}
.links{{display:flex;align-items:center;gap:22px;flex-wrap:wrap}}
.links a:not(.btn){{text-decoration:none;color:var(--muted)}}
.menu-btn{{display:none;background:none;border:1px solid var(--line);color:inherit;font-size:1.3rem;padding:4px 12px;border-radius:var(--r)}}
.hero{{padding:calc(var(--pad)*1.3) 0;background:{hero_bg};color:{hero_text}}}
.hero h1{{font-size:clamp(2.2rem,5vw,4rem);max-width:16ch}}
.hero-center{{text-align:center}}.hero-center h1{{margin:auto}}.hero-center .row{{justify-content:center}}
.lead{{font-size:1.2rem;max-width:46ch;margin-top:18px;opacity:.85}}.hero-center .lead{{margin-inline:auto}}
.hero .btn{{background:{p['on_a'] if hero_on_grad else p['a']};color:{p['a'] if hero_on_grad else p['on_a']};border-color:transparent}}
.hero .btn.ghost{{background:transparent;color:inherit;border-color:currentColor}}
.two{{display:grid;grid-template-columns:1.1fr .9fr;gap:48px;align-items:center}}
.visual{{aspect-ratio:1;position:relative}}
.visual span{{position:absolute;border-radius:var(--r);background:var(--surface);border:1px solid var(--line);box-shadow:0 20px 40px #0002}}
.visual span:nth-child(1){{inset:0 25% 35% 0;background:var(--a)}}
.visual span:nth-child(2){{inset:30% 0 0 30%;background:var(--b)}}
.visual span:nth-child(3){{inset:55% 55% 5% 5%}}
.sec{{padding:var(--pad) 0}}
h2{{font-size:clamp(1.7rem,3vw,2.5rem);margin-bottom:36px}}
.grid{{display:grid;gap:22px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}}
.feat-list .grid{{grid-template-columns:1fr}}
.feat-list .card{{display:grid;grid-template-columns:56px 1fr;column-gap:18px}}.feat-list .card h3,.feat-list .card p{{grid-column:2}}.feat-list .ico{{grid-row:span 2}}
.card{{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:26px}}
.card h3{{margin-bottom:8px}}.card p,.card li{{color:var(--muted)}}
.ico{{font-size:1.8rem;margin-bottom:10px}}
.stats{{background:var(--surface);padding:48px 0}}
.statrow{{display:flex;justify-content:space-around;gap:24px;flex-wrap:wrap;text-align:center}}
.statrow strong{{display:block;font-size:2.4rem;font-family:{hf};color:var(--a)}}.statrow span{{color:var(--muted)}}
.gal{{display:grid;grid-template-columns:repeat(4,1fr);grid-auto-rows:120px;gap:14px}}
.tile{{border-radius:var(--r);background:linear-gradient(135deg,hsl(var(--k),70%,55%),hsl(calc(var(--k) + 50),70%,45%))}}
.t2{{grid-row:span 2}}.t3{{grid-column:span 2}}
.price .amt{{font-size:2.6rem;font-family:{hf};color:var(--text);margin:8px 0 14px}}.price small{{font-size:1rem;color:var(--muted)}}
.price ul{{list-style:none;padding:0;margin-bottom:22px;display:grid;gap:6px}}
.price.hot{{border:2px solid var(--a);transform:translateY(-8px)}}
blockquote p{{color:var(--text);font-size:1.15rem}}blockquote footer{{margin-top:12px;color:var(--muted)}}
.cta{{background:linear-gradient(135deg,var(--a),var(--b));color:var(--on-a);border-radius:var(--r);padding:56px 28px;text-align:center}}
.cta h2{{margin-bottom:10px}}.cta p{{margin-bottom:24px}}
.foot{{border-top:1px solid var(--line);padding:36px 0;color:var(--muted)}}
.frow{{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;align-items:center}}.frow nav{{display:flex;gap:18px}}
@media(max-width:760px){{.two{{grid-template-columns:1fr}}.visual{{max-height:260px}}.gal{{grid-template-columns:repeat(2,1fr)}}.price.hot{{transform:none}}}}
"""
    if js:
        css += """@media(max-width:760px){.menu-btn{display:block}.links{display:none;width:100%;flex-direction:column;align-items:flex-start;padding-bottom:14px}.nav.open .links{display:flex}.nav-in{flex-wrap:wrap}}
.js .reveal{opacity:0;transform:translateY(16px);transition:opacity .6s,transform .6s}.js .reveal.in{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){.js .reveal{opacity:1;transform:none;transition:none}}
"""
    return css


LEVELS = {"easy": 2, "medium": 3, "hard": 99}  # sections kept per page; medium and easy still end with a call to action
HEADS = {
    "about": ("About us", "Who we are and why we do this work."),
    "services": ("What we do", "Practical help, from the first call to launch day."),
    "pricing": ("Pricing", "Pick a plan now and change it whenever you like."),
    "gallery": ("Our work", "A look at recent projects."),
    "blog": ("Latest from the blog", "Guides, news and stories from our team."),
    "contact": ("Get in touch", "Send a message and we will reply within one working day."),
    "faq": ("Questions, answered", "Quick answers to what people ask most."),
}
NAMES = [("Ana Rivera", "Founder"), ("Dev Patel", "Engineering"), ("Mia Chen", "Design"), ("Leo Brandt", "Support")]
FAQS = [("How do I get started?", "Create a free account and follow the short setup guide."),
        ("Can I cancel any time?", "Yes. There are no contracts and no cancellation fees."),
        ("Do you offer support?", "Every plan includes email support, and Pro adds priority replies."),
        ("Is my data safe?", "Data is encrypted in transit and at rest, and you always own it.")]
POSTS = ["5 ways to save time every week", "What we learned this year", "A beginner's guide to getting started",
         "Behind the scenes with our team", "Customer story: from idea to launch", "Small changes, big results"]


def _footer(brand, keys, fname):
    links = "".join(f'<a href="{fname(k)}">{LABELS[k]}</a>' for k in keys)
    return (f'<footer class="foot"><div class="wrap frow"><strong>{brand}</strong><nav>{links}</nav>'
            f'<small>© 2026 {brand}. All rights reserved.</small></div></footer>')


def _head(key):
    t, s = HEADS[key]
    return f'<section class="pagehead"><div class="wrap"><h1>{t}</h1><p class="lead">{s}</p></div></section>'


def _story(r, topic, brand):
    return (f'<section class="sec"><div class="wrap two"><div><h2>Our story</h2><p>{brand} started in {r.randint(2009, 2022)} with one idea: '
            f'{topic} should be easier for everyone. We kept the team small, listened closely and built only what people asked for.</p></div>'
            '<div class="card"><h3>What we value</h3><ul class="vals"><li>Clear communication</li><li>Fair prices</li><li>Work that lasts</li></ul></div></div></section>')


def _team(r):
    c = "".join(f'<article class="card"><div class="avatar" style="--k:{r.randint(0, 360)}"></div><h3>{n}</h3><p>{t}</p></article>'
                for n, t in r.sample(NAMES, r.choice([3, 4])))
    return f'<section class="sec"><div class="wrap"><h2>The team</h2><div class="grid team">{c}</div></div></section>'


def _process():
    steps = [("Tell us your goals", "A short call to understand what you need."), ("We plan and build", "You see progress at every stage."),
             ("Launch and support", "We stay with you after go-live.")]
    li = "".join(f"<li><h3>{a}</h3><p>{b}</p></li>" for a, b in steps)
    return f'<section class="sec"><div class="wrap"><h2>How it works</h2><ol class="steps">{li}</ol></div></section>'


def _faq(r):
    d = "".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in r.sample(FAQS, r.choice([3, 4])))
    return f'<section class="sec"><div class="wrap narrow"><h2>Common questions</h2>{d}</div></section>'


def _contact(brand):
    return ('<section class="sec"><div class="wrap two"><form class="contact-form card" novalidate action="mailto:hello@example.com" method="post" enctype="text/plain">'
            '<label>Name<input name="name" required></label><label>Email<input type="email" name="email" required></label>'
            '<label>Message<textarea name="message" rows="5" required></textarea></label>'
            '<button class="btn" type="submit">Send message</button><p class="note" role="status"></p></form>'
            f'<div><h3>Visit or call</h3><p>12 Market Street<br>hello@example.com<br>+1 555 0100</p><p>Open Monday to Friday, 9am to 5pm.</p></div></div></section>')


EXTRA_CSS = """.links a.on{color:var(--text);font-weight:600}
.pagehead{padding:calc(var(--pad)*.7) 0 40px;background:var(--surface);border-bottom:1px solid var(--line)}.pagehead h1{font-size:clamp(2rem,4vw,3.2rem)}
.narrow{max-width:760px}details{border:1px solid var(--line);border-radius:var(--r);padding:14px 18px;margin-bottom:10px;background:var(--surface)}
summary{cursor:pointer;font-weight:600}details p{margin-top:8px;color:var(--muted)}
.avatar{width:72px;height:72px;border-radius:50%;margin:0 auto 12px;background:linear-gradient(135deg,hsl(var(--k),65%,55%),hsl(calc(var(--k) + 50),65%,42%))}.team .card{text-align:center}
.steps{list-style:none;padding:0;counter-reset:s;display:grid;gap:18px}.steps li{counter-increment:s;display:grid;grid-template-columns:48px 1fr;column-gap:16px}
.steps li::before{content:counter(s);grid-row:span 2;width:44px;height:44px;border-radius:50%;background:var(--a);color:var(--on-a);display:grid;place-items:center;font-weight:700}.steps p{color:var(--muted)}
.post .tile{height:140px;margin-bottom:14px}.vals{padding-left:18px;color:var(--muted)}
.contact-form{display:grid;gap:14px}.contact-form label{display:grid;gap:4px;font-weight:600}
.contact-form input,.contact-form textarea{padding:11px;border:1px solid var(--line);border-radius:var(--r);background:var(--bg);color:var(--text);font:inherit}
.note{min-height:1.5em}.top-btn{position:fixed;right:18px;bottom:18px;width:46px;height:46px;border-radius:50%;border:0;background:var(--a);color:var(--on-a);font-size:1.2rem;cursor:pointer}
.theme-btn{background:none;border:1px solid var(--line);color:inherit;border-radius:var(--r);padding:4px 10px;cursor:pointer}
html.inv{filter:invert(1) hue-rotate(180deg)}
"""

JS_BASE = """document.documentElement.classList.add('js');
const nav=document.querySelector('.nav'),btn=document.querySelector('.menu-btn');
if(btn)btn.addEventListener('click',()=>{const o=nav.classList.toggle('open');btn.setAttribute('aria-expanded',o)});
"""



HEADS.update({
    "shop": ("All products", "Everything in the store, in one place."),
    "deals": ("Deals", "Limited-time prices on customer favourites."),
    "cart": ("Your cart", "Review your items before checkout."),
    "projects": ("Projects", "Things I have built, made and finished."),
    "journal": ("Journal", "Notes, lessons and the occasional mistake."),
    "gear": ("Gear", "The tools and kit I rely on."),
    "articles": ("Articles", "Clear, researched writing on the topics you care about."),
    "guides": ("Guides", "Step-by-step help from beginner to confident."),
    "topics": ("Topics", "Browse everything by subject."),
})
LABELS = dict(home="Home", about="About", services="Services", pricing="Pricing", gallery="Gallery", blog="Blog", contact="Contact",
              faq="FAQ", shop="Shop", deals="Deals", product="Product", cart="Cart", projects="Projects", journal="Journal",
              gear="Gear", articles="Articles", guides="Guides", topics="Topics")
RECIPES = {
    "company": {
        "home": ["hero", "features", "stats", "testimonials", "gallery", "pricing", "cta"],
        "about": ["head", "story", "stats", "team", "testimonials", "cta"],
        "services": ["head", "features", "process", "pricing", "faq", "cta"],
        "pricing": ["head", "pricing", "faq", "cta"], "gallery": ["head", "gallery", "testimonials", "cta"],
        "blog": ["head", "blog", "cta"], "contact": ["head", "contact", "faq"], "faq": ["head", "faq", "cta"]},
    "ecommerce": {
        "home": ["hero", "features", "categories", "products", "promo", "testimonials", "cta"],
        "shop": ["head", "categories", "products", "cta"], "deals": ["head", "products", "promo"],
        "product": ["pdetail", "products", "testimonials"], "cart": ["head", "cart", "features"],
        "about": ["head", "story", "team", "cta"], "contact": ["head", "contact", "faq"], "faq": ["head", "faq", "cta"]},
    "hobby": {
        "home": ["hero", "showcase", "journey", "blog", "cta"], "projects": ["head", "showcase", "cta"],
        "journal": ["head", "blog", "cta"], "gear": ["head", "gear", "faq"],
        "about": ["head", "story", "journey", "cta"], "contact": ["head", "contact", "faq"]},
    "information": {
        "home": ["hero", "topics", "articles", "stats", "cta"], "articles": ["head", "articles", "cta"],
        "guides": ["head", "guide", "faq"], "topics": ["head", "topics", "articles"],
        "about": ["head", "story", "team", "cta"], "contact": ["head", "contact", "faq"], "faq": ["head", "faq", "cta"]},
}
DEFAULTS = {"company": ["home", "about", "services", "contact"], "ecommerce": ["home", "shop", "product", "cart"],
            "hobby": ["home", "projects", "journal", "about"], "information": ["home", "articles", "guides", "about"]}
PRODUCTS = [("Everyday Backpack", 49), ("Canvas Tote", 24), ("Steel Bottle", 19), ("Desk Lamp", 39), ("Wool Throw", 59),
            ("Ceramic Mug Set", 32), ("Travel Case", 29), ("Notebook Bundle", 18)]
ARTICLES = [("{t} explained in plain language", "A short introduction with no jargon."),
            ("10 common {t} mistakes to avoid", "What goes wrong most often, and how to fix it."),
            ("A beginner's checklist for {t}", "Everything to know before you start."),
            ("How {t} is changing this year", "The trends worth paying attention to."),
            ("The best tools for {t}", "Our tested picks, compared side by side."),
            ("{t}: a glossary of key terms", "Quick definitions you can scan.")]
PROJECTS = [("My first {t} project", "Beginner"), ("Weekend {t} build", "Quick make"), ("A bigger {t} challenge", "Advanced"),
            ("{t} for a friend", "Gift"), ("Trying something new in {t}", "Experiment"), ("{t}, redone from scratch", "Rebuild")]
GEAR = [("Starter kit", "Everything I began with."), ("My daily favourite", "The one I reach for first."), ("Best upgrade", "Worth every penny."),
        ("Underrated find", "Cheap and surprisingly good."), ("Wishlist item", "What I am saving for.")]
COPY = {
    "company": dict(heads=HEADLINES, subs=SUBS, b1="Start free", b2="See how it works", ftitle="Why people choose us", features=FEATURES,
                    stats=[("12k+", "active users"), ("99.9%", "uptime"), ("4.8/5", "average rating"), ("40+", "countries")], posts=POSTS,
                    suf=SUFFIX, ctat="Ready to get started?", ctax="Create your free account in under a minute.", ctab="Create account", nav="Get started"),
    "ecommerce": dict(heads=["{t}, delivered to your door", "Shop {t} you will love", "The best of {t}, all in one place", "New {t} just landed"],
                      subs=["Free shipping on orders over $50 and easy 30-day returns.", "Quality you can feel, at prices that make sense."],
                      b1="Shop now", b2="View deals", ftitle="Why shop with us",
                      features=[("🚚", "Free shipping", "On every order over $50."), ("↩️", "Easy returns", "Send anything back within 30 days."),
                                ("🔒", "Secure checkout", "Your payment details stay private."), ("💬", "Real support", "Talk to a person, not a bot.")],
                      stats=[("50k+", "orders shipped"), ("4.8/5", "customer rating"), ("2 days", "average delivery")],
                      posts=POSTS, suf=["shop", "mart", "goods", "market", "store"], ctat="Find something you will love",
                      ctax="New arrivals land every week.", ctab="Browse the shop", nav="Cart"),
    "hobby": dict(heads=["My life with {t}", "Notes from a {t} journey", "Making, learning and sharing {t}", "A little corner of the web for {t}"],
                  subs=["Projects, lessons and mistakes from someone who just loves it.", "Shared slowly, and always for the fun of it."],
                  b1="See my projects", b2="Read the journal", ftitle="What I share",
                  features=[("🛠️", "Project builds", "Step-by-step write-ups of what I make."), ("📓", "Lessons learned", "The mistakes, so you can skip them."),
                            ("🎁", "Free guides", "Simple how-tos for beginners."), ("🤝", "Community", "Meet others who enjoy it too.")],
                  stats=[("120+", "projects finished"), ("8 years", "and counting"), ("3k", "friendly followers")],
                  posts=["What my first {t} project taught me", "Five tools I could not do without", "A weekend of {t}, start to finish",
                         "Mistakes I made so you do not have to", "How I plan a new {t} project", "Showing my work for the first time"],
                  suf=["notes", "nest", "lab", "diary", "corner"], ctat="Join the community",
                  ctax="New projects and tips in your inbox, about once a month.", ctab="Subscribe", nav="Join the list"),
    "information": dict(heads=["Everything you need to know about {t}", "{t}, explained clearly", "Your guide to {t}", "Learn {t} step by step"],
                        subs=["Researched, plain-language articles you can trust.", "Short guides, clear answers and no clutter."],
                        b1="Browse articles", b2="Start with the basics", ftitle="Why readers trust us",
                        features=[("📚", "Clear guides", "Plain language, no jargon."), ("🔍", "Fact-checked", "Every article is reviewed before it goes live."),
                                  ("🆕", "Kept up to date", "We revisit articles as things change."), ("🆓", "Free to read", "No paywall and no sign-up.")],
                        stats=[("500+", "articles"), ("1M", "readers each month"), ("40", "expert contributors")],
                        posts=[a for a, _ in ARTICLES], suf=["pedia", "guide", "wiki", "hub", "digest"], ctat="Never miss an update",
                        ctax="One short email a week with our best new articles.", ctab="Subscribe", nav="Subscribe"),
}
TITLES = dict(home="Featured products", shop="All products", deals="On sale now", product="You may also like")


def _pick(recipe, level):
    out = recipe[:LEVELS.get(level, 3)]
    if level != "hard" and recipe[-1] == "cta" and "cta" not in out:
        out.append("cta")
    return out


def _nav(r, brand, js, keys, cur, fname, ty, L=None):
    style = r.choice(["split", "center"])
    style = (L or {}).get("nav", style)
    shown = [k for k in keys if not (ty == "ecommerce" and k == "cart")]
    links = "".join(f'<a href="{fname(k)}"' + (' class="on" aria-current="page"' if k == cur else "") + f'>{LABELS[k]}</a>' for k in shown)
    lab = COPY[ty]["nav"] if ty != "ecommerce" else ("Cart" if "cart" in keys else "Shop now")
    badge = ' <span class="badge" data-cart>0</span>' if ty == "ecommerce" and "cart" in keys and js else ""
    btn = '<button class="menu-btn" aria-label="Menu" aria-expanded="false">☰</button>' if js else ""
    return (f'<header class="nav nav-{style}"><div class="wrap nav-in"><a class="brand" href="{fname("home")}">{brand}</a>'
            f'<nav class="links">{links}<a class="btn small" href="#nav">{lab}{badge}</a></nav>{btn}</div></header>')


def _hero(r, topic, ty, L=None):
    L = L or {}
    c = COPY[ty]
    v = r.choice(["center", "split", "left"])
    v = L.get("hero", v)
    search = ('<form class="search" role="search" onsubmit="return false"><input type="search" placeholder="Search articles" aria-label="Search articles"></form>'
              if ty == "information" else "")
    cta = f'{search}<div class="row"><a class="btn" href="#go1">{c["b1"]}</a><a class="btn ghost" href="#go2">{c["b2"]}</a></div>'
    h, sub = r.choice(c["heads"]).format(t=topic), r.choice(c["subs"])
    h, sub = L.get("headline", h), L.get("sub", sub)  # learned text is already HTML-escaped
    if v == "split":
        return (f'<section class="hero hero-split" id="top"><div class="wrap two"><div><h1>{h}</h1><p class="lead">{sub}</p>{cta}</div>'
                f'<div class="visual" aria-hidden="true"><span></span><span></span><span></span></div></div></section>')
    return f'<section class="hero hero-{v}" id="top"><div class="wrap"><h1>{h}</h1><p class="lead">{sub}</p>{cta}</div></section>'


def _features(r, ty):
    c = COPY[ty]
    n = min(r.choice([3, 4, 6]), len(c["features"]))
    cards = "".join(f'<article class="card"><div class="ico">{i}</div><h3>{t}</h3><p>{d}</p></article>' for i, t, d in r.sample(c["features"], n))
    return (f'<section class="sec feat feat-{r.choice(["grid", "list"])} n{n}" id="features"><div class="wrap"><h2>{c["ftitle"]}</h2>'
            f'<div class="grid">{cards}</div></div></section>')


def _stats(r, ty):
    v = COPY[ty]["stats"]
    cells = "".join(f"<div><strong>{a}</strong><span>{b}</span></div>" for a, b in r.sample(v, min(3, len(v))))
    return f'<section class="sec stats"><div class="wrap statrow">{cells}</div></section>'


def _cta(ty):
    c = COPY[ty]
    act = (f'<form class="subscribe" action="mailto:hello@example.com" method="post" enctype="text/plain"><input type="email" name="email" required '
           f'placeholder="you@example.com" aria-label="Email address"><button class="btn alt" type="submit">{c["ctab"]}</button></form>'
           if ty in ("hobby", "information") else f'<a class="btn alt" href="#cta">{c["ctab"]}</a>')
    return f'<section class="sec" id="cta"><div class="wrap cta"><h2>{c["ctat"]}</h2><p>{c["ctax"]}</p>{act}</div></section>'


def _blog(r, ty, topic):
    posts = COPY[ty]["posts"]
    c = "".join(f'<article class="card post"><div class="tile" style="--k:{r.randint(0, 360)}"></div><h3>{t.format(t=topic)}</h3><p>{r.randint(3, 9)} min read</p></article>'
                for t in r.sample(posts, min(r.choice([3, 4, 6]), len(posts))))
    return f'<section class="sec"><div class="wrap"><h2>{"From the journal" if ty == "hobby" else "Recent posts"}</h2><div class="grid">{c}</div></div></section>'


def _products(r, n, sale, title):
    cards = ""
    for name, p in r.sample(PRODUCTS, n):
        old = f"<s>${round(p * 1.35)}</s> " if sale else ""
        cards += (f'<article class="card product"><div class="tile" style="--k:{r.randint(0, 360)}"></div><h3><a href="#product">{name}</a></h3>'
                  f'<p class="amt">{old}${p}</p><a class="btn small add" href="#cart">Add to cart</a></article>')
    return f'<section class="sec"><div class="wrap"><h2>{title}</h2><div class="grid prod">{cards}</div></div></section>'


def _categories(r):
    c = "".join(f'<a class="cat" href="#go1" style="--k:{r.randint(0, 360)}">{n}</a>' for n in r.sample(["Home", "Travel", "Kitchen", "Office", "Gifts", "New in"], 4))
    return f'<section class="sec"><div class="wrap"><h2>Shop by category</h2><div class="cats">{c}</div></div></section>'


def _promo():
    return ('<section class="sec"><div class="wrap promo"><div><h2>Season sale: up to 40% off</h2><p>Limited time on selected items.</p></div>'
            '<a class="btn alt" href="#go2">Shop the sale</a></div></section>')


def _pdetail(r):
    n, p = r.choice(PRODUCTS)
    return (f'<section class="sec"><div class="wrap two"><div class="tile big" style="--k:{r.randint(0, 360)}"></div><div><h1>{n}</h1>'
            f'<p class="amt">${p}</p><p class="stars">★★★★★ <small>4.8 from 212 reviews</small></p>'
            '<p>Made to last, easy to care for and designed to fit into everyday life.</p>'
            '<div class="row"><label>Quantity <input type="number" min="1" value="1" aria-label="Quantity"></label><a class="btn add" href="#cart">Add to cart</a></div>'
            '<ul class="vals"><li>Free shipping over $50</li><li>30-day returns</li></ul></div></div></section>')


def _cart(r):
    rows, tot = "", 0
    for n, p in r.sample(PRODUCTS, 3):
        q = r.randint(1, 2)
        tot += p * q
        rows += f'<tr><td>{n}</td><td>${p}</td><td><input type="number" min="1" value="{q}" data-price="{p}" aria-label="Quantity for {n}"></td></tr>'
    return ('<section class="sec"><div class="wrap two"><div class="card scroll"><table class="cart"><thead><tr><th>Item</th><th>Price</th><th>Qty</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div><aside class="card"><h3>Order summary</h3><p>Subtotal <strong class="sub">${tot:.2f}</strong></p>'
            '<p>Shipping <strong>Free</strong></p><button class="btn" type="button">Checkout</button></aside></div></section>')


def _showcase(r, topic, n):
    c = "".join(f'<article class="card post"><div class="tile" style="--k:{r.randint(0, 360)}"></div><h3>{t.format(t=topic)}</h3><p>{g}</p></article>' for t, g in r.sample(PROJECTS, n))
    return f'<section class="sec"><div class="wrap"><h2>{"Featured projects" if n < 6 else "All projects"}</h2><div class="grid">{c}</div></div></section>'


def _journey(r):
    y = r.randint(2012, 2019)
    rows = [(y, "Picked it up", "It started as a curiosity on a quiet weekend."), (y + 2, "First finished project", "Something I was proud to show people."),
            (y + 5, "Found a community", "Swapping tips with people who love it too.")]
    li = "".join(f"<li><strong>{a}</strong><h3>{b}</h3><p>{c}</p></li>" for a, b, c in rows)
    return f'<section class="sec"><div class="wrap"><h2>My journey</h2><ol class="tl">{li}</ol></div></section>'


def _gear(r):
    c = "".join(f'<article class="card"><h3>{a}</h3><p>{b}</p></article>' for a, b in r.sample(GEAR, 4))
    return f'<section class="sec"><div class="wrap"><h2>What I use</h2><div class="grid">{c}</div></div></section>'


def _topics(r):
    c = "".join(f'<a class="card topic" href="#go1"><h3>{n}</h3><p>{r.randint(8, 60)} articles</p></a>' for n in ["Basics", "Tips and tricks", "Tools", "Case studies", "News", "Glossary"])
    return f'<section class="sec"><div class="wrap"><h2>Browse by topic</h2><div class="grid">{c}</div></div></section>'


def _articles(r, topic, n):
    tags = ["Basics", "Tips", "Tools", "Case study", "News"]
    c = "".join(f'<article class="art card"><div class="tile" style="--k:{r.randint(0, 360)}"></div><div><small>{r.choice(tags)} · {r.randint(3, 12)} min read</small>'
                f'<h3>{t.format(t=topic)}</h3><p>{x}</p></div></article>' for t, x in r.sample(ARTICLES, n))
    return f'<section class="sec"><div class="wrap"><h2>Latest articles</h2><div class="alist">{c}</div></div></section>'


def _guide(topic):
    return ('<section class="sec"><div class="wrap guide"><nav class="toc card" aria-label="On this page"><strong>On this page</strong>'
            '<a href="#g1">What it is</a><a href="#g2">Getting started</a><a href="#g3">Common mistakes</a></nav><article>'
            f'<h2 id="g1">What is {topic}?</h2><p>A plain-language overview of the basics, written for people who are new to {topic}.</p>'
            '<h2 id="g2">Getting started</h2><p>Begin with one small goal, learn the key terms, and build from there. Most people need only a few sessions to feel confident.</p>'
            '<h2 id="g3">Common mistakes</h2><p>Trying to learn everything at once is the most common one. Pick one topic, finish it, then move on to the next.</p></article></div></section>')


EXTRA_CSS2 = """[hidden]{display:none!important}
.badge{display:inline-block;min-width:1.4em;padding:0 6px;margin-left:4px;border-radius:99px;background:var(--on-a);color:var(--a);font-size:.8em;text-align:center}
.prod{grid-template-columns:repeat(auto-fill,minmax(210px,1fr))}.product h3 a{text-decoration:none}.product .tile{height:160px;margin-bottom:14px}
.amt{font-weight:700}.product .amt{margin:6px 0 12px;color:var(--text)}.amt s{color:var(--muted);font-weight:400}.stars{color:var(--b)}
.cats{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}
.cat{display:flex;align-items:flex-end;min-height:130px;padding:16px;border-radius:var(--r);text-decoration:none;color:#fff;font-weight:700;font-size:1.15rem;background:linear-gradient(160deg,hsl(var(--k),65%,45%),hsl(calc(var(--k) + 40),65%,30%))}
.promo{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;background:linear-gradient(135deg,var(--a),var(--b));color:var(--on-a);border-radius:var(--r);padding:36px}
.big{min-height:340px}.two h1{font-size:clamp(1.8rem,3.5vw,2.8rem)}
.cart{width:100%;border-collapse:collapse}.cart th,.cart td{text-align:left;padding:10px;border-bottom:1px solid var(--line)}.cart input{width:70px;padding:6px}.scroll{overflow-x:auto}
.search input,.subscribe input{padding:12px 16px;border-radius:var(--r);border:1px solid var(--line);background:var(--surface);color:var(--text);font:inherit;min-width:min(320px,100%)}
.search{margin-top:24px}.subscribe{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
.alist{display:grid;gap:16px}.art{display:grid;grid-template-columns:140px 1fr;gap:18px;align-items:center}.art .tile{height:100px}.topic{text-decoration:none;display:block}
.tl{list-style:none;padding:0 0 0 22px;margin:0;border-left:3px solid var(--a);display:grid;gap:22px}.tl strong{color:var(--a)}
.guide{display:grid;grid-template-columns:240px 1fr;gap:40px}.toc{position:sticky;top:90px;align-self:start;display:grid;gap:8px}.toc a{color:var(--muted)}
.guide h2{margin:28px 0 10px}.guide h2:first-child{margin-top:0}.guide p{max-width:68ch}
@media(max-width:760px){.guide{grid-template-columns:1fr}.toc{position:static}.art{grid-template-columns:1fr}}
"""
JS_MID = """document.querySelectorAll('a[href^="#"]:not([href="#"])').forEach(a=>a.addEventListener('click',e=>{
  const t=document.querySelector(a.getAttribute('href'));
  if(t){e.preventDefault();t.scrollIntoView({behavior:'smooth'});nav&&nav.classList.remove('open')}}));
const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}}),{threshold:.15});
document.querySelectorAll('.sec .card, .gal, .statrow').forEach(el=>{el.classList.add('reveal');io.observe(el)});
const cnt=()=>{try{return +localStorage.cart||0}catch(e){return 0}};
const paint=()=>document.querySelectorAll('[data-cart]').forEach(b=>b.textContent=cnt());paint();
document.querySelectorAll('.add').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();try{localStorage.cart=cnt()+1}catch(x){}paint();a.textContent='Added ✓'}));
document.querySelectorAll('input[type=search]').forEach(i=>i.addEventListener('input',()=>{const q=i.value.toLowerCase();document.querySelectorAll('.art').forEach(a=>{a.hidden=!a.textContent.toLowerCase().includes(q)})}));
"""
JS_HARD = """const tb=document.createElement('button');tb.className='top-btn';tb.textContent='↑';tb.setAttribute('aria-label','Back to top');tb.hidden=true;document.body.append(tb);
tb.onclick=()=>scrollTo({top:0,behavior:'smooth'});addEventListener('scroll',()=>{tb.hidden=scrollY<500});
document.querySelectorAll('.contact-form').forEach(f=>f.addEventListener('submit',e=>{
  const note=f.querySelector('.note');
  const bad=[...f.querySelectorAll('[required]')].filter(i=>!i.value.trim()||(i.type==='email'&&!/^\\S+@\\S+\\.\\S+$/.test(i.value)));
  e.preventDefault();
  if(bad.length){note.textContent='Please check: '+bad.map(i=>i.name).join(', ')+'.';bad[0].focus()}
  else{note.textContent='Thanks! Connect this form to your email service to receive messages.';f.reset()}}));
const rows=document.querySelectorAll('.cart input[data-price]');
if(rows.length){const sum=()=>{let t=0;rows.forEach(i=>{t+=i.value*i.dataset.price});document.querySelector('.sub').textContent='$'+t.toFixed(2)};rows.forEach(i=>i.addEventListener('input',sum))}
const tg=document.createElement('button');tg.className='theme-btn';tg.textContent='◐';tg.setAttribute('aria-label','Switch light and dark colors');
const lk=document.querySelector('.links');if(lk)lk.append(tg);
try{if(localStorage.inv==='1')document.documentElement.classList.add('inv')}catch(e){}
tg.onclick=()=>{const on=document.documentElement.classList.toggle('inv');try{localStorage.inv=on?'1':'0'}catch(e){}};
"""


# small pieces of JS_HARD that learned examples can switch on at lower levels
SNIP_TOP = JS_HARD[:JS_HARD.index("document.querySelectorAll('.contact-form')")]
SNIP_THEME = JS_HARD[JS_HARD.index("const tg="):]


def _js(level, L=None):
    out = JS_BASE + (JS_MID if level != "easy" else "") + (JS_HARD if level == "hard" else "")
    feats = (L or {}).get("js", [])
    if level == "easy" and ("reveal" in feats or "smooth" in feats):
        out += JS_MID
    if level != "hard":
        out += (SNIP_TOP if "backtotop" in feats else "") + (SNIP_THEME if "theme" in feats else "")
    return out


# ---------------------------------------------------------------------------------------------
# Training. The person uploads the HTML/CSS/JS of a website they like; analyze() reads the files and
# returns a small style profile (colours, corners, width, heading font, hero layout, nav style, section
# order, headline, JS features). The page keeps these profiles in the browser; generate() then remixes
# them with the seed. Nothing is uploaded anywhere.
# ---------------------------------------------------------------------------------------------
_BLOCKS = {"header", "nav", "section", "footer", "aside"}
_DIV_KW = r"hero|banner|feature|pric|testimon|gallery|portfolio|faq|contact|team|stats?|cta|product|categor|promo|blog|about|process|timeline|newsletter|services?"
_RULES = [  # (section the engine knows, pattern looked for in a block's classes, ids and headings); first match wins
    ("products", r"product|\bshop\b|catalog|\bstore\b|add to cart|best.?sellers?"),
    ("pricing", r"pric|\bplans?\b|\btiers?\b"),
    ("testimonials", r"testimon|review|praise|customers? say|what (people|clients|customers)"),
    ("faq", r"faq|accordion|questions"),
    ("contact", r"contact|get in touch|reach us"),
    ("team", r"\bteam\b|\bstaff\b|our people"),
    ("stats", r"\bstats?\b|statrow|counter|metric|kpi|by the numbers"),
    ("cart", r"\bcart\b|basket|checkout"),
    ("categories", r"categor|collections?\b"),
    ("promo", r"promo|\bsale\b|discount"),
    ("process", r"process|how it works|\bsteps?\b|workflow"),
    ("journey", r"timeline|journey|history|milestone"),
    ("story", r"\babout\b|\bstory\b|mission|who we are"),
    ("guide", r"\btoc\b|table of contents|on this page|\bguide\b"),
    ("gear", r"\bgear\b|\bkit\b|\btools?\b|equipment"),
    ("topics", r"\btopics?\b|browse by"),
    ("blog", r"\bblog\b|\bposts?\b|\bnews\b|latest|journal|articles?\b"),
    ("gallery", r"gallery|portfolio|\bwork\b|projects?\b|showcase|case stud"),
    ("cta", r"\bcta\b|call.to.action|sign ?up|subscribe|newsletter|get started|\bjoin\b|ready to"),
    ("features", r"feature|benefit|service|\bwhy\b|offer|perk|what we do"),
]
_FIT = {"gallery": ("gallery", "showcase"), "blog": ("blog", "articles")}  # same idea, different name per site type


class _Scan(HTMLParser):
    """Walks one HTML page and keeps its top-level blocks (header, sections, footer), plus inline CSS and JS."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.css, self.js = [], [], []
        self.cur, self.nest, self.raw = None, 0, None
        self.cap, self.buf, self.want_p = None, [], False
        self.h1 = self.p = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag in ("style", "script"):
            self.raw = tag
            return
        if a.get("style"):
            self.css.append("x{" + a["style"] + "}")
        ident = (a.get("class", "") + " " + a.get("id", "")).lower()
        if tag == "h2":
            self.want_p = False
        if tag in ("h1", "h2", "h3") or (tag == "p" and self.want_p and not self.cap):
            self.cap, self.buf = tag, []
        if self.cur is None:
            if tag in _BLOCKS or (tag == "div" and re.search(_DIV_KW, ident)):
                self.cur = dict(tag=tag, own=f"{tag} {ident}", deep=[], heads=[], tags=Counter(), h1="")
                self.nest = 1
            return
        if tag == self.cur["tag"]:
            self.nest += 1
        self.cur["tags"][tag] += 1
        if tag == "input" and a.get("type") == "email":
            self.cur["tags"]["email"] += 1
        if ident.strip():
            self.cur["deep"].append(ident)

    def handle_endtag(self, tag):
        if self.raw == tag:
            self.raw = None
            return
        if self.cap and tag == self.cap:
            text = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            self.cap = None
            if tag == "h1":
                if self.h1 is None and text:
                    self.h1, self.want_p = text, True
                if self.cur is not None and text:
                    self.cur["h1"] = text
            elif tag == "p":
                self.want_p = False
                if self.p is None and text:
                    self.p = text
            if self.cur is not None and tag != "p" and text:
                self.cur["heads"].append(text.lower())
        if self.cur is not None and tag == self.cur["tag"]:
            self.nest -= 1
            if self.nest == 0:
                self.blocks.append(self.cur)
                self.cur = None

    def handle_data(self, d):
        if self.raw == "style":
            self.css.append(d)
        elif self.raw == "script":
            self.js.append(d)
        elif self.cap:
            self.buf.append(d)


def _read_page(text):
    s = _Scan()
    try:
        s.feed(text)
        s.close()
    except Exception:
        pass
    if s.cur is not None:
        s.blocks.append(s.cur)
    return s


def _colors(bodies):
    """Every colour used in declarations, as (hue 0-360, saturation %, lightness %)."""
    out = []
    for m in re.finditer(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", bodies):
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        hh, ll, ss = colorsys.rgb_to_hls(*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
        out.append((hh * 360, ss * 100, ll * 100))
    for m in re.finditer(r"rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})", bodies):
        hh, ll, ss = colorsys.rgb_to_hls(*(min(255, int(v)) / 255 for v in m.groups()))
        out.append((hh * 360, ss * 100, ll * 100))
    for m in re.finditer(r"hsla?\(\s*(-?[\d.]+)(?:deg)?\s*[, ]\s*([\d.]+)%\s*[, ]\s*([\d.]+)%", bodies):
        out.append((float(m.group(1)) % 360, float(m.group(2)), float(m.group(3))))
    return out


def _circ_mean(hues):
    return round(math.degrees(math.atan2(sum(math.sin(math.radians(h)) for h in hues),
                                         sum(math.cos(math.radians(h)) for h in hues))) % 360)


def _page_is_dark(css):
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if any(x.strip() in ("body", "html", ":root") for x in sel.split(",")):
            m = re.search(r"(?:^|;)\s*(?:background(?:-color)?|--(?:bg|background|body-bg)[\w-]*)\s*:\s*([^;]+)", body)
            c = _colors(m.group(1)) if m else []
            if c:
                return c[0][2] < 40
    return None


def _rules_for(css, classes):
    """Declarations of every rule whose selector uses one of the classes or ids, spaces removed."""
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if any(re.search(r"[.#]" + re.escape(c) + r"(?![\w-])", sel) for c in classes):
            out.append(re.sub(r"\s+", "", body.lower()))
    return ";".join(out)


def _clean_font(stack):
    s = re.sub(r"!important", "", stack, flags=re.I).strip().rstrip(";")
    if not s or len(s) > 140 or re.search(r"[{}<>;\\]|url\(|var\(|inherit|initial|unset", s, re.I):
        return None
    if not re.search(r"serif|monospace|system-ui|cursive|fantasy", s, re.I):
        s += ", sans-serif"
    return s


def _fonts(css):
    heading = body_font = None
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        m = re.search(r"font-family\s*:\s*([^;]+)", body)
        f = _clean_font(m.group(1)) if m else None
        if not f:
            continue
        if re.search(r"(^|[\s,.#>])(h[1-3]|[\w-]*(heading|title|brand|logo)[\w-]*)(?![\w-])", sel.strip(), re.I):
            heading = heading or f
        elif any(x.strip() in ("body", "html", ":root") for x in sel.split(",")):
            body_font = body_font or f
    return heading or body_font


def _concept(b):
    own = b["own"] + " " + " ".join(b["heads"])
    deep = " ".join(b["deep"])[:600]
    for text in (own, deep):
        for key, pat in _RULES:
            if re.search(pat, text):
                return key
    t = b["tags"]
    if t["details"] >= 2:
        return "faq"
    if t["blockquote"]:
        return "testimonials"
    if t["textarea"]:
        return "contact"
    if t["form"] and t["email"]:
        return "cta"
    if t["table"]:
        return "cart"
    if t["article"] >= 3:
        return "blog"
    if t["img"] >= 6:
        return "gallery"
    if t["h3"] >= 3:
        return "features"
    return None


def _hero_variant(b, css):
    t, cls = b["tags"], b["own"].split()[1:]
    rules = _rules_for(css, cls)
    if t["img"] or t["picture"] or t["video"] or re.search(r"grid-template-columns:(repeat\(2|1fr1fr|1\.\d+fr)", rules):
        return "split"
    if re.search(r"cent(er|re)", b["own"]) or "text-align:center" in rules:
        return "center"
    return "left"


def _layout(scan, css, site):
    order, hero, nav = [], None, None
    for i, b in enumerate(scan.blocks):
        own = b["own"]
        is_hero = bool(re.search(r"hero|masthead|jumbotron|splash|banner", own)) or (hero is None and b["h1"] and i < 3 and b["tag"] != "footer")
        if b["tag"] in ("header", "nav") and not is_hero:
            if nav is None:
                nav = "center" if (re.search(r"cent(er|re)", own) or "justify-content:center" in _rules_for(css, own.split()[1:])) else "split"
            continue
        if b["tag"] == "footer":
            continue
        if is_hero and hero is None:
            hero = _hero_variant(b, css)
            continue
        if site in RECIPES:
            c = _concept(b)
            home = RECIPES[site]["home"]
            key = next((k for k in _FIT.get(c, (c,)) if k in home and k not in ("hero", "cta")), None)
            if key and key not in order:
                order.append(key)
    return order, hero, nav


def _js_features(js, css):
    checks = dict(
        smooth=(js + css, r"scrollIntoView|scroll-behavior|behavior\s*:\s*['\"]smooth"),
        reveal=(js, r"IntersectionObserver"),
        backtotop=(js, r"scrollTo\s*\(|scrollTop\s*=|pageYOffset|scrollY"),
        theme=(js, r"prefers-color-scheme|dark-?mode|theme|classList\.toggle\(\s*['\"](dark|light|inv)"),
        menu=(js, r"hamburger|menu|nav-?toggle"),
        form=(js, r"addEventListener\(\s*['\"]submit|checkValidity|onsubmit"),
        storage=(js, r"localStorage|sessionStorage"),
    )
    return [k for k, (text, pat) in checks.items() if text and re.search(pat, text, re.I)]


def _clip(text, lo, hi):
    text = (text or "").strip()
    return _html.escape(text, quote=False) if lo <= len(text) <= hi else None


def analyze(files_json, site="company"):
    """files_json: {file name: text}. Returns JSON {profile, swatches, files, pages} describing the style of those files."""
    files = json.loads(files_json)
    site = site if (site in RECIPES or site == "any") else "company"
    scans = {n: _read_page(t) for n, t in files.items() if re.search(r"\.html?$", n, re.I)}
    css_parts = [t for n, t in files.items() if n.lower().endswith(".css")]
    js_parts = [t for n, t in files.items() if n.lower().endswith(".js")]
    for sc in scans.values():
        css_parts += sc.css
        js_parts += sc.js
    css = re.sub(r"/\*.*?\*/", "", "\n".join(css_parts), flags=re.S)
    js = "\n".join(js_parts)
    bodies = " ".join(re.findall(r"\{([^{}]*)\}", css))
    prof = {}

    cols = _colors(bodies)
    vivid = [c for c in cols if c[1] >= 28 and 14 <= c[2] <= 82]
    if vivid:
        buckets = Counter(int(c[0] // 30) % 12 for c in vivid)
        b1 = buckets.most_common(1)[0][0]
        main = [c for c in vivid if int(c[0] // 30) % 12 == b1]
        prof["hue"] = _circ_mean([c[0] for c in main])
        prof["sat"] = max(40, min(90, int(sorted(c[1] for c in main)[len(main) // 2])))
        for bk, _n in buckets.most_common():
            if min((bk - b1) % 12, (b1 - bk) % 12) >= 2:
                prof["hue2"] = _circ_mean([c[0] for c in vivid if int(c[0] // 30) % 12 == bk])
                break
    dark = _page_is_dark(css)
    if dark is not None:
        prof["dark"] = dark

    rad = []
    for v, u in re.findall(r"border-radius\s*:\s*([\d.]+)(px|rem|em|%)?", bodies):
        x = float(v) * (16 if u in ("rem", "em") else 1)
        if u != "%" and 0 <= x < 40:
            rad.append(x)
    if rad:
        prof["radius"] = int(sorted(rad)[len(rad) // 2])
    widths = [int(w) for w in re.findall(r"max-width\s*:\s*(\d{3,4})px", bodies) if 880 <= int(w) <= 1500]
    if widths:
        prof["width"] = Counter(widths).most_common(1)[0][0]
    font = _fonts(css)
    if font:
        prof["font"] = font

    home = next((n for n in scans if n.lower() in ("index.html", "index.htm", "home.html")), next(iter(scans), None))
    if home:
        sc = scans[home]
        order, hero, nav = _layout(sc, css, site)
        if hero:
            prof["hero"] = hero
        if nav:
            prof["nav"] = nav
        if len(order) >= 2:
            prof["order"] = order
        if site != "any":  # copy is only reused for the site type it was written for
            h, sub = _clip(sc.h1, 8, 90), _clip(sc.p, 15, 150)
            if h:
                prof["headline"] = h
            if sub:
                prof["sub"] = sub
    feats = _js_features(js, css)
    if feats:
        prof["js"] = feats

    sw = []
    if "hue" in prof:
        s = prof.get("sat", 72)
        sw = [f"hsl({prof['hue']},{s}%,45%)"]
        if "hue2" in prof:
            sw.append(f"hsl({prof['hue2']},{s}%,50%)")
        sw.append(f"hsl({prof['hue']},30%,8%)" if prof.get("dark") else f"hsl({prof['hue']},40%,96%)")
    return json.dumps(dict(profile=prof, swatches=sw, files=len(files), pages=len(scans)))


_GROUPS = [("colours", ("hue", "hue2", "sat", "dark")), ("corners and width", ("radius", "width")), ("heading font", ("font",)),
           ("hero layout", ("hero",)), ("navigation", ("nav",)), ("section order", ("order",)), ("headline", ("headline", "sub")),
           ("scripts", ("js",))]


def _resolve(samples, strength, lr):
    """Chooses, for this seed, which learned traits to reuse. Each trait group is taken from a random example,
    so several examples get remixed; strength (0-100) is the chance that a group is used at all."""
    out = {}
    try:
        p = max(0.0, min(1.0, float(strength) / 100))
    except (TypeError, ValueError):
        p = 0.7
    for name, keys in _GROUPS:
        pool = [s for s in samples if any(k in s for k in keys)]
        if not pool or lr.random() >= p:
            continue
        pick = lr.choice(pool)
        out.update({k: pick[k] for k in keys if k in pick})
        out.setdefault("_used", []).append(name)
    return out


def meta():
    """Page lists per site type, used by the web UI."""
    return json.dumps({t: dict(pages=[[k, LABELS[k]] for k in rec], defaults=DEFAULTS[t]) for t, rec in RECIPES.items()})


def generate(seed, topic="your business", mood="any", level="medium", pages=None, js=True, site="company", learned="[]", strength=70):
    """Returns JSON with every page of a multi-page site (files = real files, previews = single-file versions)."""
    seed = int(seed)
    r = random.Random(seed)
    site = site if site in RECIPES else "company"
    recipes = RECIPES[site]
    topic = (topic or "your business").strip()
    m = MOODS.get(mood, MOODS["any"])
    try:
        samples = json.loads(learned) if isinstance(learned, str) else (learned or [])
        samples = [x for x in samples if isinstance(x, dict)]
        L = _resolve(samples, strength, random.Random(seed * 7919 + 17))  # own random stream: untrained output never changes
    except Exception:  # damaged training data: generate as if untrained
        L = {}
    if m is not MOODS["any"]:  # an explicit mood keeps its own corners, fonts and light/dark choice
        for k in ("dark", "radius", "font"):
            L.pop(k, None)
    keys = ["home"] + [k for k in recipes if k != "home" and k in (pages or [])]
    fname = lambda k: "index.html" if k == "home" else k + ".html"
    D = lambda *ks: next((fname(k) for k in ks if k in keys), "index.html")
    P = lambda k: fname(k) if k in keys else "#"
    nav, go1, go2 = {
        "company": (D("contact", "pricing"), D("contact", "pricing"), fname("services") if "services" in keys else "#features"),
        "ecommerce": (D("cart", "shop"), D("shop"), D("deals", "shop")),
        "hobby": ("index.html#cta", D("projects"), D("journal")),
        "information": ("index.html#cta", D("articles"), D("guides", "topics")),
    }[site]
    brand = (r.choice(PREFIX) + r.choice(COPY[site]["suf"])).capitalize()
    css = _css(r, _palette(r, m["dark"], L), m, js, L) + EXTRA_CSS + EXTRA_CSS2
    script = _js(level, L) if js else ""
    build = dict(hero=lambda: _hero(r, topic, site, L), features=lambda: _features(r, site), stats=lambda: _stats(r, site),
                 gallery=lambda: _gallery(r), testimonials=lambda: _testimonials(r), pricing=lambda: _pricing(r), cta=lambda: _cta(site),
                 head=lambda: _head(k), story=lambda: _story(r, topic, brand), team=lambda: _team(r), process=_process,
                 faq=lambda: _faq(r), blog=lambda: _blog(r, site, topic), contact=lambda: _contact(brand),
                 products=lambda: _products(r, 4 if k in ("home", "product") else 8, k == "deals", TITLES.get(k, "Products")),
                 categories=lambda: _categories(r), promo=_promo, pdetail=lambda: _pdetail(r), cart=lambda: _cart(r),
                 showcase=lambda: _showcase(r, topic, 3 if k == "home" else 6), journey=lambda: _journey(r), gear=lambda: _gear(r),
                 topics=lambda: _topics(r), articles=lambda: _articles(r, topic, 3 if k == "home" else 6), guide=lambda: _guide(topic))
    files, previews = {}, {}
    for k in keys:
        secs = _pick(recipes[k], level)
        if k == "home":  # home gets a different section order per seed
            tail = ["cta"] if secs[-1] == "cta" else []
            mid = secs[1:len(secs) - len(tail)]
            r.shuffle(mid)
            if L.get("order"):  # sections the learned site showed go in its order, the rest follow
                o = L["order"]
                mid.sort(key=lambda s: o.index(s) if s in o else len(o))
            secs = secs[:1] + mid + tail
        body = "\n".join([_nav(r, brand, js, keys, k, fname, site, L)] + [build[s]() for s in secs] + [_footer(brand, keys, fname)])
        for token, dest in (("#nav", nav), ("#go1", go1), ("#go2", go2), ("#cta", go1), ("#contact", D("contact", "pricing")),
                            ("#cart", P("cart")), ("#product", P("product"))):
            body = body.replace(f'href="{token}"', f'href="{dest}"')
        link, tag = '<link rel="stylesheet" href="style.css">', '<script src="script.js"></script>'
        page = (f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
                f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>{LABELS[k]} – {brand}</title>\n{link}\n</head>\n'
                f'<body>\n{body}\n' + (tag + "\n" if js else "") + '</body>\n</html>\n')
        files[fname(k)] = page
        previews[fname(k)] = page.replace(link, f"<style>{css}</style>").replace(tag, f"<script>{script}</script>")
    files["style.css"] = css
    if js:
        files["script.js"] = script
    return json.dumps(dict(seed=seed, brand=brand, pages=[fname(k) for k in keys], files=files, previews=previews, learned=L.get("_used", [])))
