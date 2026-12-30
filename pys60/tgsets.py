# tgsets.py - what stands on the pages of tgpages.py: new chats, my profile, all settings,
# privacy, devices, chat folders, members. Touch phones only. Python 2.2 syntax.

import os
import time
import appuifw
import filepick
import gallery
import lang
import tgui
import tgdroid as D
import tgpages as T
from lang import tr
from tgpages import head, note, row, person, field, push, back
from tgui import to_u


def me(app):
    return "u%d" % (app.client.me or 0)


def fail(app):
    """For on_err: says what went wrong; the page shows again as it was."""
    def bad(e, app=app):
        app.load_failed(e)
        app.redraw()
    return bad


def switch(app, name, on):
    app.cfg.set(name, on and "1" or "0")
    app.cfg.save()
    app.redraw()


def choose(app, title, labels, on, act):
    """A list to choose one of: act(number)."""
    items = []
    for i in range(len(labels)):
        items.append((labels[i], lambda act=act, i=i: act(i)))
    app.view.open_pop(D.ListPop(title, items, on))


def ask(app, title, text, yes, act, tick=None, red=1):
    app.view.open_pop(T.Ask(title, text, yes, act, tick, red))


# ---------------------------------------------------------------- choosing people and chats

def people(app):
    """My contacts, by name."""
    cl = app.client
    rows = []
    for k in app.contacts or []:
        if k != me(app):
            rows.append((to_u(cl.peer_name(k)).lower(), k))
    rows.sort()
    return map(lambda r: r[1], rows)


def everybody(app):
    """Contacts, then other people I have a chat with."""
    keys = people(app)
    for k in app.aa_people():
        if k not in keys:
            keys.append(k)
    return keys


def chats(app):
    keys = [me(app)]
    for r in app.dialogs + (app.archived or []):
        if r["key"] not in keys:
            keys.append(r["key"])
    return keys


def writable(app):
    keys = []
    for k in chats(app):
        if app.client.can_write(k):
            keys.append(k)
    for k in people(app):
        if k not in keys:
            keys.append(k)
    return keys


def need_contacts(app):
    if app.contacts is None:
        app.client.get_contacts(app.got_contacts, app.load_failed)


def matching(page, keys):
    q = page.query()
    if not q:
        return keys
    cl = page.app.client
    out = []
    for k in keys:
        if to_u(cl.peer_name(k)).lower().find(q) >= 0:
            out.append(k)
    return out


def pick(app, title, keys, done, chosen=None, none=0):
    """People or chats to tick, then done(keys). chosen=None: one tap is the answer, done(key).
    none=1: nobody at all is an answer too."""
    need_contacts(app)
    many = chosen is not None

    def build(page, keys=keys, many=many, none=none, done=done):
        app = page.app
        rows = []
        for k in matching(page, keys(app)):
            if many:
                act = lambda page=page, k=k: toggle(page, k)
                rows.append(person(app, k, act, tick=k in page.data["on"]))
            else:
                rows.append(person(app, k, lambda k=k, done=done: done(k)))
        if many:
            n = len(page.data["on"])
            page.sub = tr(u"%d selected") % n
            page.fab = None
            if n or none:
                page.fab = page.data["fab"]
        if app.contacts is None:
            page.empty = tr(u"Loading contacts...")
        else:
            page.empty = tr(u"No results")
        return rows
    page = T.Page(app, title, build, search=1)
    page.data = {"on": list(chosen or [])}
    page.data["fab"] = ("done", lambda page=page, done=done: done(page.data["on"]))
    push(app, page)


def toggle(page, k):
    on = page.data["on"]
    if k in on:
        on.remove(k)
    else:
        on.append(k)
    page.draw()


# ---------------------------------------------------------------- new message

def new_message(app):
    """The round pen button."""
    need_contacts(app)

    def build(page):
        app = page.app
        rows = []
        q = page.query()
        if not q:
            rows = [row(tr(u"New group"), lambda app=app: new_group(app), icon="group"),
                    row(tr(u"New contact"), lambda app=app: new_contact(app), icon="personadd"),
                    row(tr(u"New channel"), lambda app=app: new_channel(app), icon="horn24"),
                    head(tr(u"Contacts"))]
            if app.contacts is None:
                rows.append(note(tr(u"Loading contacts...")))
            elif not app.contacts:
                rows.append(note(tr(u"No contacts")))
        for k in matching(page, people(app)):
            rows.append(person(app, k, lambda app=app, k=k: T.to_chat(app, k)))
        if q:
            rows.append(row(tr(u"Look up on Telegram"), lambda page=page: look_up(page),
                            icon="search", sub=page.text("find")))
        return rows
    push(app, T.Page(app, tr(u"New message"), build, search=1))


def look_up(page):
    T.rest(page.app)
    page.app.lookup(page.text("find").encode("utf-8"))


def saving(app):
    app.status(tr(u"Saving..."))


def new_group(app):
    pick(app, tr(u"New group"), people, lambda keys, app=app: group_name(app, keys), [])


def group_name(app, keys):
    def build(page, keys=keys):
        rows = [field("name", tr(u"Group name"), 128), head(tr(u"%d members") % (len(keys) + 1))]
        for k in keys:
            rows.append(person(page.app, k, None))
        return rows

    def make(keys=keys, app=app):
        name = app.view.text("name")
        if not name:
            app.show_toast(tr(u"New group"), tr(u"Type a name first."))
            return
        T.rest(app)
        saving(app)

        def ok(key, missing, app=app):
            app.done_wait()
            app.refresh_all()
            if key is None:
                back(app, len(app.pages))
                return
            T.to_chat(app, key)
            if missing:
                app.show_toast(tr(u"New group"), tr(u"Could not add %d people: their privacy "
                                                    u"settings do not allow it.") % missing)
        app.client.create_group(keys, name, ok, fail(app))
    push(app, T.Page(app, tr(u"New group"), build, fab=("done", make)))


def new_channel(app):
    def build(page):
        return [field("name", tr(u"Channel name"), 128), field("about", tr(u"Description"), 255, 1),
                note(tr(u"You can add an optional description of your channel."))]

    def make(app=app):
        page = app.view
        name = page.text("name")
        if not name:
            app.show_toast(tr(u"New channel"), tr(u"Type a name first."))
            return
        T.rest(app)
        saving(app)

        def ok(key, app=app):
            app.done_wait()
            app.refresh_all()
            channel_kind(app, key)
        app.client.create_channel(name, page.text("about"), ok, fail(app))
    push(app, T.Page(app, tr(u"New channel"), build, fab=("done", make)))


def channel_kind(app, key):
    """Private with a link, or public with a name."""
    def build(page):
        d = page.data
        rows = [head(tr(u"Channel type")),
                row(tr(u"Private channel"), lambda page=page: put(page, "open", 0),
                    on=not d["open"], sub=tr(u"Only people with the link can join")),
                row(tr(u"Public channel"), lambda page=page: put(page, "open", 1),
                    on=d["open"], sub=tr(u"Anyone can find it by its name"))]
        if d["open"]:
            rows.append(head(tr(u"Link")))
            rows.append(field("link", u"t.me/", 32))
            rows.append(note(tr(u"Letters a-z, digits and underscores, at least 5.")))
        return rows

    def done(app=app, key=key):
        page = app.view
        if not page.data["open"]:
            T.to_chat(app, key)
            return
        T.rest(app)
        saving(app)
        app.client.set_public(key, page.text("link"), lambda res, app=app, key=key:
                              (app.done_wait(), T.to_chat(app, key)), fail(app))
    page = T.Page(app, tr(u"Channel type"), build, fab=("done", done))
    page.data = {"open": 0}
    app.pages = app.pages[:1]           # the channel exists: no way back to its name
    push(app, page)


def put(page, name, v):
    page.data[name] = v
    page.draw()


def new_contact(app):
    def build(page):
        return [field("first", tr(u"First name")), field("last", tr(u"Last name")),
                field("phone", tr(u"Phone number with country code"), 20)]

    def save(app=app):
        page = app.view
        phone = page.text("phone")
        if not page.text("first") or len(phone) < 5:
            app.show_toast(tr(u"New contact"), tr(u"Type a name and a phone number."))
            return
        T.rest(app)
        saving(app)

        def ok(key, app=app):
            app.done_wait()
            if key is None:
                app.show_toast(tr(u"New contact"), tr(u"This number is not on Telegram yet."))
                return
            app.contacts = None
            T.to_chat(app, key)
        app.client.import_contact(phone, page.text("first"), page.text("last"), ok, fail(app))
    page = T.Page(app, tr(u"New contact"), build, fab=("done", save))
    page.val["phone"] = u"+"
    push(app, page)


def forward(app, m):
    """Where a message goes."""
    def to(key, app=app, m=m, src=app.chat_key):
        back(app, len(app.pages))
        app.forward_to(src, m, key)
    pick(app, tr(u"Forward to..."), writable, to)


# ---------------------------------------------------------------- my profile

class PickPhoto(D.Gallery):
    """One picture of the phone; done(path)."""
    ONE = 1

    def __init__(self, app, done):
        D.Gallery.__init__(self, app, None)
        self.done = done
        self.leave = self.close

    def touch_act(self, a):
        self.done(a[1])

    def back(self):
        return 0


def pick_photo(app, key=None):
    """A new picture for me, or for a group or channel."""
    def done(path, app=app, key=key):
        out = app.media.folder + "myphoto.jpg"
        back(app)
        saving(app)

        def ready(good, app=app, out=out, key=key):
            if not good:
                app.done_wait()
                app.show_toast(tr(u"Profile photo"), tr(u"Telegram could not use this picture."))
                return
            app.client.send_photo(key, out, lambda res, app=app: (
                app.done_wait(), app.show_toast(tr(u"Profile photo"), tr(u"Saved")),
                app.redraw()), fail(app))
        gallery.shrink(path, out, 640, ready, 0)
    v = PickPhoto(app, done)
    push(app, v)
    v.open()


def drop_photo(app):
    def go(tick, app=app):
        saving(app)
        app.client.drop_photo(lambda app=app: (app.done_wait(), app.redraw()), fail(app))
    ask(app, tr(u"Remove photo"), tr(u"Remove your current profile photo?"), tr(u"Remove"), go)


def birthday_text(b):
    if not b:
        return tr(u"Not set")
    t = u"%02d.%02d" % (b[0], b[1])
    if b[2]:
        t = t + u".%d" % b[2]
    return t


def pick_birthday(page):
    """Day, month, year, one list after the other."""
    app = page.app
    old = page.data.get("birthday") or (1, 1, 0)

    def day(i, app=app, page=page, old=old):
        def month(j, i=i, app=app, page=page, old=old):
            def year(k, i=i, j=j, page=page):
                y = 0
                if k:
                    y = 2025 - k
                put(page, "birthday", (i + 1, j + 1, y))
            y = 0
            if old[2]:
                y = 2025 - old[2]
            choose(app, tr(u"Year"), [tr(u"Do not show")] + map(lambda n: unicode(str(2024 - n)),
                                                               range(110)), y, year)
        choose(app, tr(u"Month"), numbers(12), old[1] - 1, month)
    choose(app, tr(u"Day"), numbers(31), old[0] - 1, day)


def numbers(n):
    return map(lambda i: unicode(str(i + 1)), range(n))


def edit_profile(app):
    p = app.client.peer(me(app))
    my = app.my or {}

    def build(page):
        app = page.app
        p = app.client.peer(me(app))
        rows = [row(tr(u"Set profile photo"), lambda app=app: pick_photo(app), icon="addphoto",
                    blue=1)]
        if p.get("photo_id"):
            rows.append(row(tr(u"Remove photo"), lambda app=app: drop_photo(app), icon="del",
                            red=1))
        return rows + [
            head(tr(u"Your name")), field("first", tr(u"First name")),
            field("last", tr(u"Last name")),
            head(tr(u"Your bio")), field("about", tr(u"Bio"), 70),
            note(tr(u"A few words about you: age, city, what you do.")),
            row(tr(u"Birthday"), lambda page=page: pick_birthday(page), icon="cake",
                value=birthday_text(page.data.get("birthday"))),
            row(tr(u"Username"), lambda app=app: edit_username(app), icon="at",
                value=p.get("username") and u"@" + to_u(p["username"]) or tr(u"None"))]

    def save(app=app, my=my):
        page = app.view
        if not page.text("first"):
            app.show_toast(tr(u"Edit profile"), tr(u"Type a name first."))
            return
        T.rest(app)
        cl = app.client
        p = cl.peer(me(app))
        steps = []
        names = (page.text("first"), page.text("last"))
        if names != (to_u(p.get("first")), to_u(p.get("last"))):
            steps.append(lambda ok, bad, cl=cl, n=names: cl.save_name(n[0], n[1], ok, bad))
        about = page.text("about")
        if about != to_u(my.get("about")):
            steps.append(lambda ok, bad, cl=cl, t=about: cl.save_about(t, ok, bad))
        b = page.data.get("birthday")
        if b != my.get("birthday"):
            steps.append(lambda ok, bad, cl=cl, b=b: cl.save_birthday(b, ok, bad))
        if steps:
            saving(app)

        def step(steps=steps, app=app, page=page):
            if steps:
                steps.pop(0)(lambda page=page: page.data["step"](), fail(app))
                return
            app.done_wait()
            app.my = None
            if app.view is page:
                back(app)
        page.data["step"] = step
        step()
    page = T.Page(app, tr(u"Edit profile"), build, tools=(("done", save),))
    page.val = {"first": to_u(p.get("first")), "last": to_u(p.get("last")),
                "about": to_u(my.get("about"))}
    page.data = {"birthday": my.get("birthday")}
    push(app, page)


def edit_username(app):
    def build(page):
        return [field("name", tr(u"Username"), 32),
                note(tr(u"People can find you by this name without knowing your phone number. "
                        u"Letters a-z, digits and underscores, at least 5. Leave it empty to "
                        u"have none."))]

    def save(app=app):
        T.rest(app)
        saving(app)
        name = app.view.text("name")
        if name[:1] == u"@":
            name = name[1:]
        app.client.save_username(name, lambda app=app: (app.done_wait(), back(app)), fail(app))
    page = T.Page(app, tr(u"Username"), build, tools=(("done", save),))
    page.val["name"] = to_u(app.client.peer(me(app)).get("username"))
    push(app, page)


# ---------------------------------------------------------------- settings

def load_mine(app):
    if app.my is None:
        def ok(d, app=app):
            app.my = d
            app.redraw()
        app.client.my_data(ok, app.load_failed)


def settings(app):
    if app.client is not None and app.client.me is not None:
        load_mine(app)
    push(app, T.Page(app, tr(u"Settings"), settings_rows))


def settings_rows(page):
    app = page.app
    cl = app.client
    rows = []
    if cl is not None and cl.me is not None:
        k = me(app)
        p = cl.peer(k)
        if app.my is None:
            load_mine(app)               # it was edited
        edit = lambda app=app: edit_profile(app)
        page.tools = (("edit", edit),)
        about = to_u((app.my or {}).get("about")) or tr(u"Add a few words about yourself")
        rows = [T.Row("card", to_u(p["name"]), edit, key=k, sub=tr(u"online")),
                head(tr(u"Account"))]
        if p.get("phone"):
            rows.append(row(u"+" + to_u(p["phone"]), lambda app=app, t=u"+" + to_u(p["phone"]):
                            app.put_clipboard(t), sub=tr(u"Tap to copy your phone number")))
        name = tr(u"None")
        if p.get("username"):
            name = u"@" + to_u(p["username"])
        rows = rows + [
            row(name, lambda app=app: edit_username(app), sub=tr(u"Username")),
            row(about, edit, sub=tr(u"Bio")),
            head(tr(u"Settings")),
            row(tr(u"Notifications"), lambda app=app: notifications(app), icon="bell"),
            row(tr(u"Privacy and security"), lambda app=app: privacy(app), icon="lock"),
            row(tr(u"Data and storage"), lambda app=app: storage(app), icon="disk"),
            row(tr(u"Chat settings"), lambda app=app: chat_settings(app), icon="text"),
            row(tr(u"Chat folders"), lambda app=app: folders(app), icon="folder"),
            row(tr(u"Devices"), lambda app=app: devices(app), icon="devices")]
        if app.shop() is not None:
            rows.append(row(tr(u"Stickers"), lambda app=app: sticker_page(app), icon="sticker"))
        rows = rows + [
            row(tr(u"Calls"), lambda app=app: calls(app), icon="call")]
    else:
        rows.append(row(tr(u"Chat settings"), lambda app=app: chat_settings(app), icon="text"))
    rows = rows + [
        row(tr(u"Language"), lambda app=app: languages(app), icon="lang",
            value=to_u(lang.NAMES.get(lang.current, u"English"))),
        head(tr(u"Help")),
        row(tr(u"Connection"), app.connection, icon="wifi",
            sub=tr(u"Where RetroTele connects to the network")),
        row(tr(u"Telegram API key"), lambda app=app: app.settings_do(1), icon="key",
            sub=tr(u"Built-in key or your own")),
        row(tr(u"About"), app.about, icon="info")]
    if cl is not None and cl.me is not None:
        rows.append(note(u""))
        rows.append(row(tr(u"Log out"), lambda app=app: log_out(app), icon="logout", red=1))
    return rows


def sticker_page(app):
    import stickers
    stickers.settings(app)


def log_out(app):
    def go(tick, app=app):
        app.status(tr(u"Logging out..."))
        app.client.logout(lambda app=app: (app.done_wait(), app.logged_out()))
    ask(app, tr(u"Log out"), tr(u"Log out of Telegram?"), tr(u"Log out"), go)


def notifications(app):
    def build(page):
        app = page.app
        rows = [head(tr(u"New messages"))]
        now = app.notify_mode()
        for i, t, s in ((0, tr(u"Off"), None),
                        (1, tr(u"In-app banner"), tr(u"And a short note in the background")),
                        (2, tr(u"Popup for every message"), None)):
            rows.append(row(t, lambda app=app, i=i: keep(app, "notify", i), on=i == now, sub=s))
        rows.append(note(tr(u"To mute one chat, hold it in the chat list.")))
        return rows
    push(app, T.Page(app, tr(u"Notifications"), build))


def keep(app, name, v):
    app.cfg.set(name, str(v))
    app.cfg.save()
    app.redraw()


def chat_settings(app):
    def build(page):
        app = page.app
        n = app.text_size()
        names = []
        for i in range(len(tgui.TEXT_SIZES)):
            names.append(app.text_size_name(i))
        backs = map(lambda b: tr(b[0]), tgui.CHAT_BACKGROUNDS)
        if tgui.DARK:
            backs[0] = tr(u"Dark")
        b = min(app.chat_bg(), len(backs) - 1)
        return [head(tr(u"Look")),
                row(tr(u"Dark theme"), lambda app=app: app.set_dark(not tgui.DARK),
                    icon="moon", sw=tgui.DARK),
                row(tr(u"Text size"), lambda app=app, l=names, n=n: choose(
                    app, tr(u"Text size"), l, n, lambda i, app=app: keep(app, "text_size", i)),
                    icon="size", value=names[n]),
                row(tr(u"Chat background"), lambda app=app, l=backs, b=b: choose(
                    app, tr(u"Chat background"), l, b, lambda i, app=app: keep(app, "chat_bg", i)),
                    icon="palette", value=backs[b])]
    push(app, T.Page(app, tr(u"Chat settings"), build))


def languages(app):
    def build(page):
        rows = []
        for c in lang.offered():
            rows.append(row(to_u(lang.NAMES[c]), lambda app=page.app, c=c: set_language(app, c),
                            on=c == lang.current))
        rows.append(note(tr(u"Only languages your phone's font can draw are listed.")))
        return rows
    push(app, T.Page(app, tr(u"Language"), build))


def set_language(app, c):
    lang.load(c)
    app.cfg.set("lang", c)
    app.cfg.save()
    D.CACHE.clear()
    app.list_view.near = {}
    app.pages[-1].title = tr(u"Language")
    app.pages[0].title = tr(u"Settings")
    app.redraw()


def calls(app):
    def build(page):
        app = page.app
        modes = [tr(u"Off"), tr(u"Normal"), tr(u"High")]
        on = app.cfg.get("aa") == "1"
        rows = [row(tr(u"Mic boost in calls"), lambda app=app, m=modes: choose(
                    app, tr(u"Mic boost in calls"), m, app.mic_boost(),
                    lambda i, app=app: keep(app, "mic_boost", i)),
                    icon="mic", value=modes[app.mic_boost()]),
                head(tr(u"Auto-answer calls")),
                row(tr(u"Auto-answer"), lambda app=app, on=on: switch(app, "aa", not on), sw=on)]
        if on:
            ids = map(lambda i: "u" + i, app.aa_ids())
            outs = [tr(u"Earpiece"), tr(u"Speaker")]
            waits = map(lambda n: u"%d s" % n, app.AA_DELAYS)
            now = list(app.AA_DELAYS).index(app.aa_delay())
            rows = rows + [
                row(tr(u"Chosen contacts"), lambda app=app, ids=ids: pick(
                    app, tr(u"Choose contacts"), everybody,
                    lambda keys, app=app: aa_people(app, keys), ids, 1),
                    value=unicode(str(len(ids)))),
                row(tr(u"Delay"), lambda app=app, w=waits, n=now: choose(
                    app, tr(u"Delay"), w, n,
                    lambda i, app=app: keep(app, "aa_delay", app.AA_DELAYS[i])), value=waits[now]),
                row(tr(u"Sound"), lambda app=app, o=outs: choose(
                    app, tr(u"Sound"), o, app.aa_route(),
                    lambda i, app=app: keep(app, "aa_route", i)), value=outs[app.aa_route()])]
        rows.append(note(tr(u"Calls from the chosen contacts are answered by themselves.")))
        return rows
    push(app, T.Page(app, tr(u"Calls"), build))


def aa_people(app, keys):
    app.cfg.set("aa_ids", ",".join(map(lambda k: k[1:], keys)))
    app.cfg.save()
    back(app)


# ---------------------------------------------------------------- data and storage

def save_places(app):
    """[(label, folder)]: where saved files can go; the first is the app's own folder."""
    out = [(tr(u"RetroTele folder"), "")]
    names = {"C": tr(u"Phone memory"), "E": tr(u"Mass memory"), "F": tr(u"Memory card")}
    for d in filepick.drives():
        d = str(d)[:1].upper()
        if names.has_key(d):
            out.append((u"%s (%s:\\Download)" % (names[d], d), d + ":\\Download\\"))
    return out


def storage(app):
    def build(page):
        app = page.app
        size = 0
        for p in app.cache_files():
            try:
                size = size + os.path.getsize(p)
            except:
                pass
        places = save_places(app)
        now = 0
        for i in range(len(places)):
            if places[i][1] == app.cfg.get("save_dir", ""):
                now = i
        fast = not app.full_check()
        return [head(tr(u"Files")),
                row(tr(u"Auto-download pictures"), lambda app=app: switch(
                    app, "auto_photos", not app.auto_photos()), icon="photo",
                    sw=app.auto_photos()),
                row(tr(u"Save files to"), lambda app=app, p=places, n=now: choose(
                    app, tr(u"Save files to"), map(lambda x: x[0], p), n,
                    lambda i, app=app, p=p: keep(app, "save_dir", p[i][1])),
                    icon="save", sub=places[now][0]),
                head(tr(u"Storage")),
                row(tr(u"Clear cache"), lambda app=app: clear(app), icon="broom",
                    value=tgui.file_size(size),
                    sub=tr(u"Cached pictures and audio; saved files stay")),
                row(tr(u"Show data folder"), None, icon="info", sub=to_u(app.dir)),
                head(tr(u"Speed")),
                row(tr(u"Fast mode"), lambda app=app: app.set_full_check(not app.full_check()),
                    icon="flash", sw=fast),
                note(tr(u"Skips the SHA-256 check of received data: 2-3x faster loading."))]
    push(app, T.Page(app, tr(u"Data and storage"), build))


def clear(app):
    app.clear_cache()
    app.redraw()


# ---------------------------------------------------------------- privacy

LEVELS = (u"Everybody", u"My contacts", u"Nobody")
# (Telegram's name, line, question)
RULES = (("phone", u"Phone number", u"Who can see my phone number"),
         ("found", u"Find by number", u"Who can find me by my phone number"),
         ("seen", u"Last seen and online", u"Who can see when I was last online"),
         ("photo", u"Profile photo", u"Who can see my profile photo"),
         ("about", u"Bio", u"Who can see my bio"),
         ("birthday", u"Birthday", u"Who can see my birthday"),
         ("fwd", u"Forwarded messages", u"Who can add a link to my account when forwarding"),
         ("calls", u"Calls", u"Who can call me"),
         ("groups", u"Groups and channels", u"Who can add me to groups"),
         ("voice", u"Voice messages", u"Who can send me voice messages"))
AWAY = ((30, u"1 month"), (91, u"3 months"), (182, u"6 months"), (365, u"1 year"),
        (548, u"18 months"), (730, u"2 years"))
QUIET = ((7, u"1 week"), (30, u"1 month"), (91, u"3 months"), (182, u"6 months"), (365, u"1 year"))


def span(table, days):
    """The line of a table that is nearest to so many days."""
    best = 0
    for i in range(len(table)):
        if abs(table[i][0] - days) < abs(table[best][0] - days):
            best = i
    return best


def level_text(r):
    if r is None:
        return u"..."
    t = tr(LEVELS[r[0]])
    if r[2] and r[0] != 2:
        t = t + u" (-%d)" % len(r[2])
    if r[1] and r[0] != 0:
        t = t + u" (+%d)" % len(r[1])
    return t


def privacy(app):
    def build(page):
        app = page.app
        d = page.data
        two = u"..."
        if d.has_key("two"):
            two = d["two"] and tr(u"On") or tr(u"Off")
        n = u"..."
        if d.has_key("blocked"):
            n = unicode(str(len(d["blocked"])))
        rows = [head(tr(u"Security")),
                row(tr(u"Blocked people"), lambda page=page: blocked(page), icon="block", value=n),
                row(tr(u"Two-step verification"), lambda app=app: app.show_toast(
                    tr(u"Two-step verification"),
                    tr(u"Change it in Telegram on another device.")), icon="key", value=two),
                row(tr(u"Devices"), lambda app=app: devices(app), icon="devices"),
                head(tr(u"Privacy"))]
        for r in RULES:
            rows.append(row(tr(r[1]), lambda page=page, r=r: rule(page, r),
                            value=level_text(d.get(r[0]))))
        rows.append(note(tr(u"Who can see your data, find you or call you.")))
        rows.append(head(tr(u"Delete my account")))
        away = d.get("away")
        t = u"..."
        i = 0
        if away is not None:
            i = span(AWAY, away)
            t = tr(AWAY[i][1])
        rows.append(row(tr(u"If I am away for"), lambda page=page, i=i: pick_away(page, i),
                        icon="timer", value=t))
        rows.append(note(tr(u"If you do not come online in that time, Telegram deletes your "
                            u"account with all messages and contacts.")))
        return rows
    page = T.Page(app, tr(u"Privacy and security"), build)
    push(app, page)
    cl = app.client

    def got(name, v, page=page):
        page.data[name] = v
        if page.app.view is page:
            page.draw()
    cl.get_password(lambda pw, got=got: got("two", pw.get("has_password", 0)), app.load_failed)
    cl.blocked(lambda keys, got=got: got("blocked", keys), app.load_failed)
    cl.account_days(lambda n, got=got: got("away", n), app.load_failed)
    for r in RULES:
        cl.privacy(r[0], lambda level, yes, no, kept, got=got, name=r[0]:
                   got(name, (level, yes, no, kept)), app.load_failed)


def pick_away(page, now):
    def go(i, page=page):
        n = AWAY[i][0]
        page.app.client.set_account_days(n, lambda res, page=page, n=n: put(page, "away", n),
                                         fail(page.app))
    choose(page.app, tr(u"If I am away for"), map(lambda a: tr(a[1]), AWAY), now, go)


def rule(over, r):
    """Who may see or do one thing."""
    app = over.app
    name = r[0]
    if over.data.get(name) is None:
        return

    def build(page, over=over, r=r, name=name):
        level, yes, no, kept = over.data[name]
        rows = [head(tr(r[2]))]
        n = 3
        if name == "found":
            n = 2
        for i in range(n):
            rows.append(row(tr(LEVELS[i]), lambda i=i, over=over, name=name, y=yes, n=no:
                            set_rule(over, name, i, y, n), on=i == level))
        if name == "found":
            return rows
        rows.append(head(tr(u"Exceptions")))
        for ok, keys, label, title in ((level != 0, yes, u"Always allow", u"Always allow"),
                                       (level != 2, no, u"Never allow", u"Never allow")):
            if ok:
                rows.append(row(tr(label), lambda over=over, name=name, k=keys, t=title:
                                exceptions(over, name, t, k), value=unicode(str(len(keys)))))
        rows.append(note(tr(u"People you choose here follow their own rule.")))
        return rows
    push(app, T.Page(app, tr(r[1]), build))


def exceptions(over, name, title, keys):
    def done(keys, over=over, name=name, title=title):
        level, yes, no, kept = over.data[name]
        if title == u"Always allow":
            yes = keys
            no = filter(lambda k, keys=keys: k not in keys, no)
        else:
            no = keys
            yes = filter(lambda k, keys=keys: k not in keys, yes)
        back(over.app)
        set_rule(over, name, level, yes, no)
    pick(over.app, tr(title), everybody, done, keys, 1)


def set_rule(over, name, level, yes, no):
    app = over.app
    old = over.data[name]

    def got(level, yes, no, kept, over=over, name=name):
        over.data[name] = (level, yes, no, kept)
        over.app.redraw()

    def bad(e, over=over, name=name, old=old):
        over.data[name] = old
        fail(over.app)(e)
    over.data[name] = (level, yes, no, old[3])      # shows at once
    app.redraw()
    app.client.set_privacy(name, level, yes, no, old[3], got, bad)


def blocked(over):
    app = over.app
    if not over.data.has_key("blocked"):
        return

    def build(page, over=over):
        app = page.app
        page.empty = tr(u"Nobody is blocked")
        rows = []
        for k in over.data["blocked"]:
            rows.append(person(app, k, lambda over=over, k=k: unblock(over, k)))
        return rows

    def add(over=over):
        def done(k, over=over):
            back(over.app)
            block(over.app, k, 1, lambda over=over, k=k: (
                over.data["blocked"].append(k), over.app.redraw()))
        pick(over.app, tr(u"Block"), everybody, done)
    push(app, T.Page(app, tr(u"Blocked people"), build, fab=("plus", add)))


def unblock(over, k):
    def go(tick, over=over, k=k):
        block(over.app, k, 0, lambda over=over, k=k: (
            over.data["blocked"].remove(k), over.app.redraw()))
    ask(over.app, tr(u"Unblock"), tr(u"Unblock %s?") % to_u(over.app.client.peer_name(k)),
        tr(u"Unblock"), go, None, 0)


def block(app, k, on, then):
    app.client.block(k, on, lambda res, then=then: then(), fail(app))


# ---------------------------------------------------------------- devices

def device_icon(a):
    t = (to_u(a.get("platform")) + u" " + to_u(a.get("device_model"))).lower()
    for w in (u"android", u"ios", u"phone", u"symbian", u"nokia"):
        if t.find(w) >= 0:
            return "phone"
    return "pc"


def device_row(app, a, act):
    now = tr(u"online")
    if not a.get("current"):
        now = tgui.short_time(a.get("date_active", 0), app.now(), app.tz)
    name = to_u(a.get("app_version"))
    if name.find(to_u(a.get("app_name"))) != 0:
        name = to_u(a.get("app_name")) + u" " + name
    where = to_u(a.get("device_model"))
    if a.get("country"):
        where = where + u", " + to_u(a["country"])
    return row(name, act, icon=device_icon(a), sub=where, value=now)


def devices(app):
    def build(page):
        app = page.app
        d = page.data
        if not d.has_key("list"):
            page.empty = tr(u"Loading details...")
            return []
        rows = [head(tr(u"This device"))]
        others = []
        for a in d["list"]:
            if a.get("current"):
                rows.append(device_row(app, a, None))
            else:
                others.append(device_row(app, a, lambda page=page, a=a: end_device(page, a)))
        if others:
            rows.append(row(tr(u"End all other sessions"), lambda page=page: end_others(page),
                            icon="block", red=1))
            rows.append(note(tr(u"Logs out every device except this one.")))
            rows.append(head(tr(u"Active sessions")))
            rows = rows + others
            rows.append(note(tr(u"Tap a session to end it.")))
        i = span(QUIET, d["days"])
        rows.append(head(tr(u"End old sessions")))
        rows.append(row(tr(u"If not used for"), lambda page=page, i=i: pick_quiet(page, i),
                        icon="timer", value=tr(QUIET[i][1])))
        return rows
    page = T.Page(app, tr(u"Devices"), build)
    push(app, page)
    load_devices(page)


def load_devices(page):
    def got(rows, days, page=page):
        page.data["list"] = rows
        page.data["days"] = days
        if page.app.view is page:
            page.draw()
    page.app.client.devices(got, fail(page.app))


def end_device(page, a):
    def go(tick, page=page, a=a):
        page.app.client.end_device(a["hash"], lambda res, page=page: load_devices(page),
                                   fail(page.app))
    ask(page.app, tr(u"End session"), tr(u"Log out %s on that device?") % to_u(a.get("app_name")),
        tr(u"End session"), go)


def end_others(page):
    def go(tick, page=page):
        page.app.client.end_other_devices(lambda res, page=page: load_devices(page),
                                          fail(page.app))
    ask(page.app, tr(u"End all other sessions"), tr(u"Logs out every device except this one."),
        tr(u"End all"), go)


def pick_quiet(page, now):
    def go(i, page=page):
        n = QUIET[i][0]
        page.app.client.device_days(n, lambda res, page=page, n=n: put(page, "days", n),
                                    fail(page.app))
    choose(page.app, tr(u"If not used for"), map(lambda a: tr(a[1]), QUIET), now, go)


# ---------------------------------------------------------------- chat folders

KINDS = (("contacts", u"Contacts", "person"), ("non_contacts", u"Other people", "personadd"),
         ("groups", u"Groups", "group"), ("broadcasts", u"Channels", "horn24"),
         ("bots", u"Bots", "apps"))
WITHOUT = (("exclude_muted", u"Muted chats", "mute"), ("exclude_read", u"Read chats", "read"),
           ("exclude_archived", u"Archived chats", "archive"))


def reload_folders(app):
    app.client.get_filters(app.got_filters, app.load_failed)


def folder_text(f):
    n = len(f.get("include_peers", [])) + len(f.get("pinned_peers", []))
    t = []
    for name, label, ic in KINDS:
        if f.get(name):
            t.append(tr(label))
    if n == 1:
        t.append(tr(u"1 chat"))
    elif n:
        t.append(tr(u"%d chats") % n)
    return u", ".join(t)


def folder_name(f):
    t = to_u(f["title"])
    if not tgui.prep(t).strip():             # only emoji there is no picture for
        t = tr(u"Folder")
    return t


def folders(app):
    def build(page):
        app = page.app
        rows = [note(tr(u"Folders group your chats; they are tabs above the chat list on all "
                        u"your devices.")),
                row(tr(u"Create new folder"), lambda app=app: folder(app, None), icon="newfolder",
                    blue=1)]
        if app.filters:
            rows.append(head(tr(u"My folders")))
        for f in app.filters:
            rows.append(row(folder_name(f), lambda app=app, f=f: folder(app, f),
                            icon="folder", sub=folder_text(f),
                            hold=lambda x, y, page=page, f=f: folder_menu(page, f, x, y)))
        if len(app.filters) > 1:
            rows.append(note(tr(u"Hold a folder to move it.")))
        return rows
    push(app, T.Page(app, tr(u"Chat folders"), build))
    reload_folders(app)


def folder_menu(page, f, x, y):
    app = page.app
    i = app.filters.index(f)
    items = []
    if i > 0:
        items.append((tr(u"Move up"), lambda app=app, i=i: move_folder(app, i, -1)))
    if i < len(app.filters) - 1:
        items.append((tr(u"Move down"), lambda app=app, i=i: move_folder(app, i, 1)))
    items.append((tr(u"Delete"), lambda app=app, f=f: drop_folder(app, f)))
    page.open_pop(D.Menu(items, (x, y)))


def move_folder(app, i, by):
    f = app.filters.pop(i)
    app.filters.insert(i + by, f)
    app.got_filters(app.filters)
    app.redraw()
    app.client.order_folders([0] + map(lambda f: f["id"], app.filters),
                             lambda res: None, fail(app))


def drop_folder(app, f, n=0):
    def go(tick, app=app, f=f, n=n):
        def ok(res, app=app, n=n):
            reload_folders(app)
            if n:
                back(app, n)
        app.client.drop_folder(f["id"], ok, fail(app))
    ask(app, tr(u"Delete folder"), tr(u"Delete this folder? The chats in it stay."),
        tr(u"Delete"), go)


def folder(app, f):
    """A folder to edit; None: a new one."""
    new = f is None
    if new:
        id = 2
        have = map(lambda x: x["id"], app.filters)
        while id in have:
            id = id + 1
        f = {"id": id, "title": u""}
    d = {}
    d.update(f)

    def build(page, new=new, f=f):
        app = page.app
        d = page.data
        inc = d.get("pinned_peers", []) + d.get("include_peers", [])
        out = d.get("exclude_peers", [])
        rows = [field("title", tr(u"Folder name"), 12), head(tr(u"Included chats")),
                row(tr(u"Choose chats"), lambda page=page, k=inc: pick(
                    page.app, tr(u"Included chats"), chats,
                    lambda keys, page=page: include(page, keys), k, 1),
                    icon="plus", value=unicode(str(len(inc))))]
        if not d.get("shared"):
            for name, label, ic in KINDS:
                rows.append(flag(page, name, label, ic))
            rows.append(head(tr(u"Excluded chats")))
            rows.append(row(tr(u"Choose chats"), lambda page=page, k=out: pick(
                page.app, tr(u"Excluded chats"), chats,
                lambda keys, page=page: exclude(page, keys), k, 1),
                icon="minus", value=unicode(str(len(out)))))
            for name, label, ic in WITHOUT:
                rows.append(flag(page, name, label, ic))
        if not new:
            rows.append(note(u""))
            rows.append(row(tr(u"Delete folder"), lambda app=app, f=f: drop_folder(app, f, 1),
                            icon="del", red=1))
        return rows

    def save(app=app):
        page = app.view
        d = page.data
        d["title"] = page.text("title")
        if not d["title"]:
            app.show_toast(tr(u"Chat folders"), tr(u"Type a name first."))
            return
        if not folder_text(d):
            app.show_toast(tr(u"Chat folders"), tr(u"Choose the chats for this folder first."))
            return
        T.rest(app)
        saving(app)

        def ok(res, app=app):
            app.done_wait()
            reload_folders(app)
            back(app)
        app.client.save_folder(d, ok, fail(app))
    title = tr(u"Edit folder")
    if new:
        title = tr(u"New folder")
    page = T.Page(app, title, build, tools=(("done", save),))
    page.data = d
    page.val["title"] = to_u(f["title"])
    push(app, page)


def flag(page, name, label, ic):
    on = page.data.get(name, 0)
    return row(tr(label), lambda page=page, n=name, on=on: put(page, n, not on), icon=ic,
               sw=on and 1 or 0)


def include(page, keys):
    d = page.data
    pinned = filter(lambda k, keys=keys: k in keys, d.get("pinned_peers", []))
    d["pinned_peers"] = pinned
    d["include_peers"] = filter(lambda k, p=pinned: k not in p, keys)
    d["exclude_peers"] = filter(lambda k, keys=keys: k not in keys, d.get("exclude_peers", []))
    back(page.app)


def exclude(page, keys):
    d = page.data
    d["exclude_peers"] = keys
    for n in ("pinned_peers", "include_peers"):
        d[n] = filter(lambda k, keys=keys: k not in keys, d.get(n, []))
    back(page.app)


# ---------------------------------------------------------------- people in a chat

def members(app, key):
    def build(page):
        page.empty = tr(u"Loading details...")
        rows = []
        for k in matching(page, page.data.get("keys", [])):
            act = None
            if k != me(page.app):
                act = lambda app=page.app, k=k: T.to_chat(app, k)
            rows.append(person(page.app, k, act))
        return rows
    page = T.Page(app, tr(u"Members"), build, search=1)
    push(app, page)
    app.client.members(key, lambda keys, page=page: put(page, "keys", keys), fail(app))


def add_members(app, key):
    def done(keys, app=app, key=key):
        back(app)

        def ok(missing, app=app):
            t = tr(u"Done")
            if missing:
                t = tr(u"Could not add %d people: their privacy settings do not allow it.") % missing
            app.show_toast(tr(u"Add members"), t)
        app.client.invite(key, keys, ok, app.load_failed)
    pick(app, tr(u"Add members"), people, done, [])


def edit_contact(app, key):
    p = app.client.peer(key)

    def build(page):
        return [field("first", tr(u"First name")), field("last", tr(u"Last name"))]

    def save(app=app, key=key):
        page = app.view
        if not page.text("first"):
            app.show_toast(tr(u"Contacts"), tr(u"Type a name first."))
            return
        T.rest(app)
        saving(app)

        def ok(app=app):
            app.done_wait()
            app.contacts = None
            back(app)
        app.client.add_contact(key, page.text("first"), page.text("last"), ok, fail(app))
    page = T.Page(app, tr(u"Add to contacts"), build, tools=(("done", save),))
    page.val = {"first": to_u(p.get("first") or p["name"]), "last": to_u(p.get("last"))}
    push(app, page)


# ---------------------------------------------------------------- what can be done with a chat

def chat_items(app, r):
    """The menu of a chat that is held in the list: [(line, action)]."""
    key = r["key"]
    cl = app.client
    items = [(tr(u"Open chat"), lambda app=app, r=r: app.open_row(r))]
    if not r.has_key("folder"):                     # a contact without a chat
        return items
    away = r.get("folder") == 1
    if not away:
        on = not r.get("pinned")
        items.append((tr(on and u"Pin" or u"Unpin"), lambda app=app, k=key, on=on:
                      cl_do(app, app.client.pin, k, on, app.load_dialogs)))
    if cl.peer(key)["kind"] != "self":
        if r.get("muted"):
            items.append((tr(u"Unmute"), lambda app=app, k=key: app.mute(k, 0)))
        else:
            items.append((tr(u"Mute"), lambda app=app, k=key: app.mute(k, 1)))
        items.append((tr(away and u"Unarchive" or u"Archive"), lambda app=app, k=key, on=not away:
                      archive(app, k, on)))
    if r.get("unread") or r.get("mark"):
        items.append((tr(u"Mark as read"), lambda app=app, r=r: app.mark_one(r)))
    else:
        items.append((tr(u"Mark as unread"), lambda app=app, r=r: mark_unread(app, r)))
    if key[0] in "hc" and not cl.peer(key).get("left"):
        items.append((tr(cl.peer(key)["kind"] == "channel" and u"Leave channel" or
                         u"Leave group"), lambda app=app, k=key: leave_chat(app, k)))
    return items + clear_items(app, key)


def clear_items(app, key):
    """Clear history and Delete chat, where Telegram allows them: [(line, action)]."""
    p = app.client.peer(key)
    if key[0] == "h" and (p["kind"] == "channel" or p.get("username") or p.get("left")):
        return []
    items = [(tr(u"Clear history"), lambda app=app, k=key: clear_chat(app, k, 1))]
    if key[0] != "h" and p["kind"] != "self":
        items.append((tr(u"Delete chat"), lambda app=app, k=key: clear_chat(app, k, 0)))
    return items


def cl_do(app, f, key, on, then):
    f(key, on, lambda res, then=then: then(), app.load_failed)


def drop_row(app, key):
    """A chat leaves the lists at once; the server's answer follows."""
    app.dialogs = filter(lambda r, k=key: r["key"] != k, app.dialogs)
    if app.archived is not None:
        app.archived = filter(lambda r, k=key: r["key"] != k, app.archived)
    app.dialogs_changed()
    app.redraw()


def archive(app, key, on):
    def ok(app=app, key=key, on=on):
        app.show_toast(tr(on and u"Archived" or u"Unarchived"), to_u(app.client.peer_name(key)))
        app.load_dialogs()
        app.client.get_dialogs(app.got_archived, app.load_failed, 50, None, 1)
    drop_row(app, key)
    app.client.archive(key, on and 1 or 0, ok, app.load_failed)


def mark_unread(app, r):
    d = app.dialog_for(r["key"]) or r
    d["mark"] = 1
    app.dialogs_changed()
    app.redraw()
    app.client.mark_unread(r["key"], 1, lambda res: None, app.load_failed)


def leave_chat(app, key):
    def go(tick, app=app, key=key):
        def ok(res, app=app, key=key):
            drop_row(app, key)
            if app.chat_key == key and app.screen in ("chat", "profile"):
                app.back_to_chats()
        app.client.leave_chat(key, ok, app.load_failed)
    title = tr(app.client.peer(key)["kind"] == "channel" and u"Leave channel" or u"Leave group")
    ask(app, title, to_u(app.client.peer_name(key)), title, go)


def clear_chat(app, key, keep):
    """Deletes all messages; keep=0: the chat as well. For whom first, then a last question."""
    title = tr(keep and u"Clear history" or u"Delete chat")

    def sure(both, app=app, key=key, keep=keep, title=title):
        text = tr(u"Delete all messages with %s? This cannot be undone.") % to_u(app.client.peer_name(key))
        if both:
            text = tr(u"Delete for me and %s") % to_u(app.client.short_name(key)) + u". " + text
        ask(app, title, text, tr(u"Delete"), lambda t, app=app, key=key, both=both, keep=keep:
            clear_now(app, key, both, keep))
    if app.client.peer(key)["kind"] == "user":
        choose(app, title, [tr(u"Delete for me"), tr(u"Delete for me and %s") %
                            to_u(app.client.short_name(key))], None, sure)
    else:
        sure(0)


def clear_now(app, key, both, keep):
    def ok(app=app, key=key, keep=keep):
        for k in app.msgs.keys():
            if k == key:
                app.msgs[k] = []
        app.done_wait()
        if keep:
            app.load_dialogs()
            app.redraw()
        else:
            drop_row(app, key)
            if app.chat_key == key and app.screen == "chat":
                app.back_to_chats()
    top = (app.dialog_for(key) or {}).get("top", 0)
    for m in app.msgs.get(key, []):
        top = max(top, m["id"])
    app.status(tr(u"Deleting..."))
    app.client.clear_history(key, both, keep, ok, app.load_failed, top)


SHARED = ((u"Photos and videos", "gallery", "PhotoVideo"), (u"Files", "file", "Document"),
          (u"Links", "link", "Url"), (u"Music", "music", "Music"),
          (u"Voice messages", "mic", "RoundVoice"))


def shared(app, key):
    """Everything of one kind that was sent in a chat; a tap goes to the message."""
    def build(page):
        return [row(tr(t), lambda app=page.app, t=t, i=i, f=f: shared_list(app, key, t, i, f), icon=i)
                for t, i, f in SHARED]
    push(app, T.Page(app, tr(u"Shared media"), build, sub=to_u(app.client.peer_name(key))))


def shared_list(app, key, title, icon, filt):
    def go(m):
        T.rest(app)
        app.pages = []
        app.jump_to_message(key, m["id"])

    def build(page):
        cl = page.app.client
        page.empty = page.data.has_key("msgs") and tr(u"Nothing here yet.") or tr(u"Loading messages...")
        rows = []
        for m in page.data.get("msgs", []):
            who = to_u(time.strftime("%d.%m.%y", time.gmtime(m["date"] + page.app.tz)))
            if m.get("from_key"):
                who = to_u(cl.short_name(m["from_key"])) + u", " + who
            rows.append(row(u" ".join(to_u(cl.preview(m)).split())[:80], lambda m=m: go(m), icon=icon, sub=who))
        if page.data.get("more"):
            rows.append(row(tr(u"Show more"), load, blue=1))
        return rows
    page = T.Page(app, tr(title), build)

    def load():
        old = page.data.get("msgs", [])

        def got(msgs):
            page.data["more"] = len(msgs) == 30
            put(page, "msgs", old + msgs)
        app.client.search_messages(key, "", got, fail(app), 30, old and old[-1]["id"] or 0,
                                   "inputMessagesFilter" + filt)
    push(app, page)
    load()


def profile_items(app, key, full):
    """More lines for the profile of a person, group or channel."""
    cl = app.client
    p = cl.peer(key)
    items = [(tr(u"Shared media"), lambda app=app, k=key: shared(app, k))]
    if p["kind"] in ("user", "bot"):
        if p["kind"] == "user":
            items.append((tr(p.get("contact") and u"Edit contact" or u"Add to contacts"),
                          lambda app=app, k=key: edit_contact(app, k)))
            if p.get("contact"):
                items.append((tr(u"Delete contact"), lambda app=app, k=key: drop_contact(app, k)))
        if full is not None:
            on = not full.get("blocked")
            items.append((tr(on and u"Block" or u"Unblock"), lambda app=app, k=key, on=on, f=full:
                          block_here(app, k, on, f)))
    elif p["kind"] in ("group", "supergroup", "channel"):
        admin = p.get("admin")
        if p["kind"] != "channel" or admin:
            items.append((tr(u"Members"), lambda app=app, k=key: members(app, k)))
        if admin or (p["kind"] != "channel" and not p.get("username")):
            items.append((tr(u"Add members"), lambda app=app, k=key: add_members(app, k)))
        if admin:
            items.append((tr(u"Invite link"), lambda app=app, k=key: invite_link(app, k)))
            items.append((tr(u"Set photo"), lambda app=app, k=key: pick_photo(app, k)))
        if not p.get("left"):
            items.append((tr(p["kind"] == "channel" and u"Leave channel" or u"Leave group"),
                          lambda app=app, k=key: leave_chat(app, k)))
    return items


def invite_link(app, key):
    app.client.invite_link(key, lambda link, app=app: app.put_clipboard(to_u(link)),
                           app.load_failed)


def drop_contact(app, key):
    def go(tick, app=app, key=key):
        def ok(app=app, key=key):
            app.contacts = None
            app.client.peer(key)["contact"] = 0
            if app.screen == "profile":
                app.view_profile(app.profile_key)
        app.client.delete_contact(key, ok, app.load_failed)
    ask(app, tr(u"Delete contact"), to_u(app.client.peer_name(key)), tr(u"Delete"), go)


def block_here(app, key, on, full):
    def go(tick, app=app, key=key, on=on, full=full):
        def ok(app=app, on=on, full=full):
            full["blocked"] = on
            if app.screen == "profile":
                app.profile_menu(app.view)
                app.redraw()
        block(app, key, on, ok)
    ask(app, tr(on and u"Block" or u"Unblock"), to_u(app.client.peer_name(key)),
        tr(on and u"Block" or u"Unblock"), go, None, on)
