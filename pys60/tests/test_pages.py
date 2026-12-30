# The pages of tgpages.py / tgsets.py without a phone: every page paints, every row does its
# work, and every question to Telegram fits the schema.
# Run: ../tools/mamba/py27/bin/python2 tests/test_pages.py [cpu]
import os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_droid.py")).read()
exec src[:src.index("\nfor dark in (1, 0):")]          # the fakes and the app
import tl, lang, tgpages as T, tgsets as S

W = tl.Writer(tl.Schema(os.path.join(HERE, "..", "schema.txt")))
calls = []


def counted(*a):
    tgbox.state["open"] = tgbox.state["open"] + 1
    return {"t": a[0]}
tgbox.open = counted


def user(i, first, last="", **k):
    u = {"_": "user", "id": i, "first_name": first, "last_name": last, "access_hash": 5 + i}
    u.update(k)
    return u

USERS = [user(1, "Sam", "Fox", contact=1), user(2, "Zo\xc3\xab", contact=1), user(3, "Bob"),
         user(7, "Me", "Myself", self=1, phone="123", username="me_too", photo={
             "_": "userProfilePhoto", "photo_id": 5, "dc_id": 2, "stripped_thumb": None})]
CHATS = [{"_": "channel", "id": 5, "title": "A group", "megagroup": 1, "access_hash": 1, "creator": 1},
         {"_": "channel", "id": 6, "title": "News", "access_hash": 1, "broadcast": 1},
         {"_": "chat", "id": 9, "title": "Small group"}]
UPDATES = {"_": "updates", "updates": [], "users": [], "chats": [CHATS[0]], "date": 0, "seq": 0}


def answer(f):
    n = f["_"]
    if n == "messages.createChat" or n == "messages.addChatUser" or n == "channels.inviteToChannel":
        return {"_": "messages.invitedUsers", "updates": UPDATES, "missing_invitees": [{}]}
    if n == "contacts.importContacts":
        return {"imported": [{"user_id": 3}]}
    if n in ("messages.deleteHistory", "channels.deleteHistory"):
        return {"_": "messages.affectedHistory", "offset": 0, "pts": 1, "pts_count": 1}
    if n == "users.getFullUser":
        return {"full_user": {"about": "hello", "birthday": {"day": 3, "month": 4}, "blocked": 0}}
    if n in ("account.updateProfile", "account.updateUsername"):
        return USERS[3]
    if n == "account.getAuthorizations":
        a = {"current": 1, "hash": 0L, "app_name": "RetroTele", "app_version": "0.38", "platform": "Symbian",
             "device_model": "808", "country": "", "date_active": NOW}
        b = {"hash": 77L, "app_name": "Telegram Web", "app_version": "1", "platform": "Linux",
             "device_model": "Firefox", "country": "India", "date_active": NOW - 90000}
        return {"authorizations": [a, b], "authorization_ttl_days": 180}
    if n in ("account.getPrivacy", "account.setPrivacy"):
        return {"rules": [{"_": "privacyValueAllowContacts"}, {"_": "privacyValueAllowUsers", "users": [3]},
                          {"_": "privacyValueDisallowUsers", "users": [2]},
                          {"_": "privacyValueAllowChatParticipants", "chats": [9]}]}
    if n == "contacts.getBlocked":
        return {"blocked": [{"peer_id": {"_": "peerUser", "user_id": 3}}]}
    if n == "account.getAccountTTL":
        return {"days": 365}
    if n == "account.getPassword":
        return {"has_password": 1}
    if n == "messages.getDialogFilters":
        return {"filters": [
            {"_": "dialogFilter", "id": 2, "title": {"text": "Work"}, "groups": 1, "bots": 1,
             "pinned_peers": [], "exclude_peers": [],
             "include_peers": [{"_": "inputPeerUser", "user_id": 1, "access_hash": 6}]},
            {"_": "dialogFilterChatlist", "id": 4, "title": {"text": "Shared"}, "pinned_peers": [],
             "include_peers": [{"_": "inputPeerUser", "user_id": 2, "access_hash": 7}]}]}
    if n == "channels.getParticipants":
        return {"participants": [{"user_id": 1}, {"user_id": 7}]}
    if n == "messages.getFullChat":
        return {"full_chat": {"participants": {"participants": [{"user_id": 1}]}}}
    if n == "messages.exportChatInvite":
        return {"link": "https://t.me/+abc"}
    if n == "contacts.getContacts":
        return {"_": "contacts.contacts", "contacts": [{"user_id": 1}, {"user_id": 2}], "users": []}
    if n.find("reateChannel") > 0 or n in ("channels.editPhoto",):
        return UPDATES
    return {"_": "boolTrue"}


class Real(tgclient.Client):
    def __init__(self):
        self.store = tgclient.Store(app.dir + "none.txt")
        self.me = 7; self.peers = {}; self.ui = app; self.net = app.net; self.typing = {}
        self.topic_of = {}; self.sessions = {}; self.cs = None; self.time_diff = 0
        for u in USERS: self.add_user(u)
        for c in CHATS: self.add_chat(c)
    def server_time(self): return NOW
    def call(self, func, ok, err, dc=None, tries=0):
        W.obj(func)                                       # fits the schema, or raises
        calls.append(func)
        app.net.later(0, lambda: ok(answer(func)))
    def get_history(self, *a, **k): pass
    def get_dialogs(self, *a, **k): pass
    def profile_photo(self, k): return None
    def typing_text(self, k): return None

app.client = Real()
app.contacts = None
app.dialogs = [dict(d, folder=0) for d in app.dialogs[:5]]
app.filters = []
opened = []
app.open_chat = lambda k: (opened.append(k), app.show_chats())
app.show_chats()


def bad():
    out = [e for e in errors if e.find("paint") >= 0 or e.find("rror") >= 0 or e.find("failed") >= 0]
    assert not out, "\n".join(out)


def run(n=6):
    for i in range(n):
        app.net.run()
        # the timers of a slide or a list that paints more rows
        tick()
    bad()


def rows(): return [r for r in app.view.rows if r.kind in ("row", "person", "card")]
def find(text): return [r for r in rows() if r.text == text][0]
def tap(text): find(text).act(); run()
def pop(i): app.view.choose(app.view.pop.items[i][1]); run()
def yes(t=0): a = app.view.pop; app.view.close_pop(); a.act(t); run()
def last(name): return [c for c in calls if c["_"] == name][-1]
def back(): appuifw.app.exit_key_handler(); run()


def look():
    """The page paints, also scrolled to its end, with the finger on a row and a long press."""
    v = app.view
    v.draw(); v.body_scroll(9999); v.render(); v.body_scroll(-9999); v.render()
    v.pointer("down", 100, 200); v.glow = 1; v.render(); v.press = v.tp = None; v.stop_timer("ltimer")
    bad()

for dark in (1, 0):
    app.set_dark(dark); assert tgui.DARK == dark
    app.contacts = None; app.my = None
    app.show_chats(); app.new_chat(); look(); run(); look()
    assert [r.key for r in rows() if r.kind == "person"] == ["u1", "u2"], [r.key for r in rows()]
    app.view.start_find(); app.view.typed(1, 2, u"zo"); look()
    assert [r.key or r.icon for r in rows()] == ["u2", "search"]
    back(); assert app.screen == "page" and not app.view.find
    # a group: choose, name, make
    tap(u"New group"); look(); assert app.view.fab is None
    find(u"Sam Fox").act(); assert app.view.fab; look(); app.view.fab[1](); run(); look()
    app.view.focus(app.view.rows[0]); app.view.typed(1, 200, u"x" * 200); look()
    assert len(app.view.val["name"]) == 128
    app.view.fab[1](); run()
    assert last("messages.createChat")["title"] == "x" * 128 and opened[-1] == "h5" and app.screen == "chats"
    assert app.pages == [] and tgbox.state["open"] == 0, tgbox.state
    # a channel, then its name
    app.new_chat(); tap(u"New channel"); app.view.val["name"] = u"Ch"; app.view.fab[1](); run(); look()
    tap(u"Public channel"); look(); app.view.val["link"] = u"abcde"; app.view.fab[1](); run()
    assert last("channels.updateUsername")["username"] == "abcde" and opened[-1] == "h5"
    # a contact
    app.new_chat(); tap(u"New contact"); look(); app.view.val.update({"first": u"Bob", "phone": u"+12345678"})
    app.view.fab[1](); run(); assert opened[-1] == "u3"
    # my profile
    app.settings(); run(); look(); find(u"@me_too"); find(u"hello")
    app.view.tools[0][1](); run(); look(); e = app.view
    find(u"Birthday").act(); pop(4); pop(5); pop(1); assert e.data["birthday"] == (5, 6, 2024)
    e.val["about"] = u"new"; e.val["last"] = u"New"; e.tools[0][1](); run(9)
    assert last("account.updateBirthday")["birthday"]["year"] == 2024 and app.view is not e
    assert [c.get("about") for c in calls if c["_"] == "account.updateProfile"][-1] == "new"
    tap(u"@me_too"); look(); app.view.val["name"] = u"@other"; app.view.tools[0][1](); run()
    assert last("account.updateUsername")["username"] == "other"
    app.view.tools[0][1](); run(); tap(u"Remove photo"); app.view.draw(); yes(); back()
    assert last("photos.updateProfilePhoto")
    # every page of the settings
    tap(u"Notifications"); look(); rows()[2].act(); assert app.notify_mode() == 2; rows()[1].act(); back()
    tap(u"Data and storage"); look(); a = app.auto_photos(); rows()[0].act(); assert app.auto_photos() != a
    find(u"Save files to").act(); app.view.draw(); pop(1); assert app.cfg.get("save_dir"); app.cfg.set("save_dir", "")
    f = app.full_check(); find(u"Fast mode").act(); assert app.full_check() != f; back()
    tap(u"Chat settings"); look(); find(u"Text size").act(); app.view.draw(); pop(3); assert app.text_size() == 3
    find(u"Dark theme").act(); assert tgui.DARK != dark; look(); app.set_dark(dark); back()
    tap(u"Calls"); look(); app.cfg.set("aa", "0"); app.redraw(); find(u"Auto-answer").act(); look()
    tap(u"Chosen contacts"); find(u"Sam Fox").act(); app.view.fab[1](); run(); assert app.aa_ids() == ["1"]
    find(u"Delay").act(); pop(2); assert app.aa_delay() == 20; app.cfg.set("aa_ids", ""); back()
    tap(u"Devices"); look(); tap(u"Telegram Web 1"); app.view.draw(); yes()
    assert last("account.resetAuthorization")["hash"] == 77
    tap(u"End all other sessions"); yes(); assert last("auth.resetAuthorizations")
    tap(u"If not used for"); pop(0); assert last("account.setAuthorizationTTL")["authorization_ttl_days"] == 7; back()
    # privacy: the rules this app does not show go back as they came
    tap(u"Privacy and security"); run(20); look(); p = app.view
    assert find(u"Calls").value == u"My contacts (-1) (+1)", find(u"Calls").value
    tap(u"Calls"); look(); tap(u"Nobody"); q = last("account.setPrivacy")
    assert [r["_"][17:] for r in q["rules"]] == ["AllowChatParticipants", "AllowUsers", "DisallowAll"], q
    tap(u"Everybody"); tap(u"My contacts"); tap(u"Never allow"); look(); find(u"Sam Fox").act(); app.view.fab[1](); run()
    q = last("account.setPrivacy")["rules"]
    assert [r["_"][17:] for r in q] == ["AllowChatParticipants", "AllowUsers", "DisallowUsers", "AllowContacts"]
    assert [u["user_id"] for u in q[2]["users"]] == [2, 1]
    assert D.glview.PAGES[-1] == 7; back()
    tap(u"Blocked people"); look(); tap(u"Bob"); yes(); assert last("contacts.unblock"); look()
    app.view.fab[1](); run(); tap(u"Sam Fox"); assert last("contacts.block"); back()
    tap(u"If I am away for"); pop(5); assert last("account.setAccountTTL")["ttl"]["days"] == 730; back()
    # folders
    tap(u"Chat folders"); look(); tap(u"Work"); look(); tap(u"Choose chats"); find(u"Zo\xeb").act(); app.view.fab[1](); run()
    find(u"Bots").act(); app.view.tools[0][1](); run(); q = last("messages.updateDialogFilter")["filter"]
    assert len(q["include_peers"]) == 2 and not q["bots"] and q["groups"], q
    tap(u"Shared"); look(); app.view.tools[0][1](); run()
    assert last("messages.updateDialogFilter")["filter"]["_"] == "dialogFilterChatlist"
    tap(u"Create new folder"); app.view.val["title"] = u"New"; app.view.tools[0][1](); assert app.view.data["id"] == 3
    find(u"Groups").act(); app.view.tools[0][1](); run(); assert last("messages.updateDialogFilter")["id"] == 3
    find(u"Work").hold(100, 200); app.view.draw(); pop(0); assert last("messages.updateDialogFiltersOrder")["order"] == [0, 4, 2]
    tap(u"Work"); tap(u"Delete folder"); yes(); assert not last("messages.updateDialogFilter").has_key("filter"); back()
    tap(u"Language"); look(); find(u"Deutsch").act(); look(); S.set_language(app, "en"); back()
    app.about(); app.view.draw(); app.close_settings(); assert app.screen == "page"
    tap(u"Connection"); look(); back(); assert app.screen == "page"
    tap(u"Log out"); app.view.draw(); app.view.close_pop(); back(); assert app.screen == "chats"

# a chat held in the list
v = app.list_view
for r in app.dialogs[:]:
    items = S.chat_items(app, r)
    assert items[1][0] == u"Unpin", items
    v.open_pop(D.Menu(items, (100, 200))); v.close_pop()
g = [r for r in app.dialogs if r["key"] == "u1"][0]
acts = dict(S.chat_items(app, g))
acts[u"Unpin"](); acts[u"Mark as unread"](); run(); assert last("messages.markDialogUnread") and g["mark"]
acts[u"Clear history"](); v.draw(); pop(1); yes(); assert last("messages.deleteHistory")["revoke"] and last("messages.deleteHistory")["just_clear"]
acts[u"Clear history"](); pop(0); yes(); assert not last("messages.deleteHistory").get("revoke")
assert [i[0] for i in S.clear_items(app, "h6")] == [] and [i[0] for i in S.clear_items(app, "u7")] == [u"Clear history"], S.clear_items(app, "u7")
acts[u"Archive"](); run(); assert last("folders.editPeerFolders")["folder_peers"][0]["folder_id"] == 1 and not app.dialog_for("u1")
acts = dict(S.chat_items(app, app.dialog_for("h5"))); acts[u"Leave group"](); yes(); assert not app.dialog_for("h5")
assert last("channels.leaveChannel")
# a contact of a search has no chat to change
assert len(S.chat_items(app, {"key": "u2"})) == 1
# the theme icon beside the name
v.draw(); a = tgui.hit_find(v.hits, 70 + D.width(None, u"RetroTele", "title") + 28, 28); d = tgui.DARK; a(); assert tgui.DARK != d
# profiles
app.back_to_chat = lambda: app.show_chats()
for key, line in (("u1", u"Block"), ("u3", u"Add to contacts"), ("h5", u"Members"), ("h6", u"Leave channel"), ("c9", u"Add members")):
    app.chat_key = key; app.view_profile(); run(); app.view.draw(); bad()
    m = dict(appuifw.app.menu); assert m.has_key(line), (key, m.keys())
    m[line](); run(); app.view.draw(); bad()
    if app.screen == "page":
        look()
        if line == u"Members": assert len(rows()) == 2
        back(); assert app.screen == "profile", app.screen
# somebody who wrote in the group: known only by name, so asked for through the message
app.chat_key = "h5"; app.client.peer("u1")["min"] = 1; app.view_profile("u1", ("h5", 9)); run()
iu = last("users.getFullUser")["id"]
assert (iu["_"], iu["msg_id"], iu["user_id"]) == ("inputUserFromMessage", 9, 1) and app.view.key_ == "u1", iu
app.client.peer("u1")["min"] = 0; app.view_profile(app.profile_key); run()
assert last("users.getFullUser")["id"]["_"] == "inputUser" and app.chat_key == "h5"
went = []; app.open_chat = went.append; app.profile_write(); del app.open_chat; assert went == ["u1"]
app.chat_key = "h5"; app.view_profile(); run(); dict(appuifw.app.menu)[u"Invite link"](); run(); assert app.clipboard == u"https://t.me/+abc"
S.edit_contact(app, "u1"); look(); app.view.tools[0][1](); run(); assert last("contacts.addContact")["id"]["user_id"] == 1
# shared media: a kind, its messages, more of them, and the way to one
app.chat_key = "h5"; app.view_profile(); run(); dict(appuifw.app.menu)[u"Shared media"](); look(); assert len(rows()) == 5
asked = []; real = app.client.search_messages; jumps = []; app.jump_to_message = lambda k, i: jumps.append((k, i))
app.client.search_messages = lambda key, q, ok, err, n, frm, filt: (asked.append((key, n, frm, filt)),
    ok([{"id": 90 - i - frm / 3, "date": NOW - i, "from_key": "u1", "out": 0, "text": "file %d" % i, "media": ""} for i in range(frm and 2 or 30)]))
tap(u"Files"); look(); assert asked == [("h5", 30, 0, "inputMessagesFilterDocument")] and len(rows()) == 31, (asked, len(rows()))
rows()[-1].act(); look(); assert asked[-1][2] == 61 and len(rows()) == 32
rows()[1].act(); assert jumps == [("h5", 89)] and not app.pages; app.client.search_messages = real; app.show_chats()
# forward: a tap on a chat sends it
app.forward_to = lambda *a: opened.append(a); app.chat_key = "h5"
app.forward_message({"id": 4}); run(); look(); tap(u"Saved Messages"); assert opened[-1] == ("h5", {"id": 4}, "u7"), opened[-1]
# a picture for my profile: photos only, one tap
import gallery
gallery.shrink = lambda p, out, side, done, whole=1: (open(out, "wb").write("jpg"), done(1))
S.pick_photo(app); app.view.finder.on = 0; app.view.finder.rows = [(3, "a.jpg", 0), (2, "b.mp4", 1)]; app.view.draw(); bad()
assert [h[4][1] for h in app.view.hits if type(h[4]) is tuple and h[4][0] == "pick"] == ["a.jpg"]
app.view.touch_act(("pick", "a.jpg")); run(); assert last("photos.uploadProfilePhoto")["file"]["parts"] == 1
# not logged in: the settings still open
app.client.me = None; app.pages = []; app.screen = "welcome"; app.settings(); look(); assert len(rows()) == 5; back(); assert app.screen == "welcome"
print "pages OK (%d calls)" % len(calls)
