# The part of tgclient.Client behind the account, privacy, device and folder pages, and what a
# chat list can do with a chat. Python 2.2 syntax like the rest of the app.


def text_b(t):
    if type(t) is type(u""):
        return t.encode("utf-8")
    return t


# a line of Privacy -> Telegram's name for it
KEYS = {"phone": "PhoneNumber", "seen": "StatusTimestamp", "photo": "ProfilePhoto",
        "fwd": "Forwards", "calls": "PhoneCall", "groups": "ChatInvite", "voice": "VoiceMessages",
        "about": "About", "birthday": "Birthday", "found": "AddedByPhone"}
ALL, CONTACTS, NOBODY = 0, 1, 2


class More:
    """Mixed into Client."""

    # ------------------------------------------------ names of things for the server

    def input_user(self, key):
        p = self.input_peer(key)
        if p["_"] == "inputPeerSelf":
            return {"_": "inputUserSelf"}
        return {"_": "inputUser", "user_id": p["user_id"], "access_hash": p["access_hash"]}

    def input_channel(self, key):
        return {"_": "inputChannel", "channel_id": long(key[1:]),
                "access_hash": self.peer(key).get("hash", 0)}

    def with_updates(self, on_ok, *args):
        """Takes in the updates of an answer, then on_ok(*args)."""
        def ok(res, self=self, on_ok=on_ok, args=args):
            if type(res) is type({}):
                self.handle_updates(res.get("updates") and type(res["updates"]) is type({}) and
                                    res["updates"] or res)
            on_ok(*args)
        return ok

    # ------------------------------------------------ new groups, channels, contacts

    def new_key(self, res):
        """The chat an answer is about."""
        if type(res.get("updates")) is type({}):
            res = res["updates"]
        for c in res.get("chats", []):
            self.add_chat(c)
            if c["_"] == "chat":
                return "c%d" % c["id"]
            if c["_"] == "channel":
                return "h%d" % c["id"]
        return None

    def create_group(self, keys, title, on_ok, on_err):
        def ok(res, self=self, on_ok=on_ok):
            key = self.new_key(res)
            self.handle_updates(res["updates"])
            on_ok(key, len(res.get("missing_invitees") or []))
        self.call({"_": "messages.createChat", "users": map(self.input_user, keys),
                   "title": text_b(title)}, ok, on_err)

    def create_channel(self, title, about, on_ok, on_err):
        def ok(res, self=self, on_ok=on_ok):
            key = self.new_key(res)
            self.handle_updates(res)
            on_ok(key)
        self.call({"_": "channels.createChannel", "broadcast": 1, "title": text_b(title),
                   "about": text_b(about)}, ok, on_err)

    def set_public(self, key, name, on_ok, on_err):
        """The t.me name of a channel."""
        self.call({"_": "channels.updateUsername", "channel": self.input_channel(key),
                   "username": text_b(name)}, on_ok, on_err)

    def invite(self, key, users, on_ok, on_err):
        """Adds people to a group or channel; a small group takes one per call."""
        def ok(res, self=self, on_ok=on_ok):
            self.handle_updates(res["updates"])
            on_ok(len(res.get("missing_invitees") or []))
        if key[0] == "h":
            self.call({"_": "channels.inviteToChannel", "channel": self.input_channel(key),
                       "users": map(self.input_user, users)}, ok, on_err)
            return
        rest = users[1:]
        if rest:
            def ok(res, self=self, key=key, rest=rest, on_ok=on_ok, on_err=on_err):
                self.handle_updates(res["updates"])
                bad = len(res.get("missing_invitees") or [])
                self.invite(key, rest, lambda n, bad=bad, on_ok=on_ok: on_ok(n + bad), on_err)
        self.call({"_": "messages.addChatUser", "chat_id": long(key[1:]),
                   "user_id": self.input_user(users[0]), "fwd_limit": 50}, ok, on_err)

    def invite_link(self, key, on_ok, on_err):
        self.call({"_": "messages.exportChatInvite", "peer": self.input_peer(key)},
                  lambda res, on_ok=on_ok: on_ok(res.get("link", "")), on_err)

    def members(self, key, on_ok, on_err, offset=0):
        """Keys of the people in a group."""
        def ok(res, on_ok=on_ok):
            parts = res.get("participants")
            if parts is None:
                parts = ((res.get("full_chat") or {}).get("participants") or {}).get("participants")
            keys = []
            for p in parts or []:
                if p.get("user_id"):
                    keys.append("u%d" % p["user_id"])
            on_ok(keys)
        if key[0] == "h":
            self.call({"_": "channels.getParticipants", "channel": self.input_channel(key),
                       "filter": {"_": "channelParticipantsRecent"}, "offset": offset,
                       "limit": 100, "hash": 0}, ok, on_err)
        else:
            self.call({"_": "messages.getFullChat", "chat_id": long(key[1:])}, ok, on_err)

    def import_contact(self, phone, first, last, on_ok, on_err):
        """on_ok(key), or on_ok(None) when that number is not on Telegram."""
        def ok(res, on_ok=on_ok):
            for u in res.get("imported", []):
                on_ok("u%d" % u["user_id"])
                return
            on_ok(None)
        self.call({"_": "contacts.importContacts", "contacts": [
            {"_": "inputPhoneContact", "client_id": 1, "phone": text_b(phone),
             "first_name": text_b(first), "last_name": text_b(last)}]}, ok, on_err)

    def add_contact(self, key, first, last, on_ok, on_err):
        self.call({"_": "contacts.addContact", "id": self.input_user(key),
                   "first_name": text_b(first), "last_name": text_b(last),
                   "phone": self.peer(key).get("phone") or ""}, self.with_updates(on_ok), on_err)

    def delete_contact(self, key, on_ok, on_err):
        self.call({"_": "contacts.deleteContacts", "id": [self.input_user(key)]},
                  self.with_updates(on_ok), on_err)

    # ------------------------------------------------ what the chat list does with a chat

    def pin(self, key, on, on_ok, on_err):
        self.call({"_": "messages.toggleDialogPin", "pinned": on,
                   "peer": {"_": "inputDialogPeer", "peer": self.input_peer(key)}}, on_ok, on_err)

    def mark_unread(self, key, on, on_ok, on_err):
        self.call({"_": "messages.markDialogUnread", "unread": on,
                   "peer": {"_": "inputDialogPeer", "peer": self.input_peer(key)}}, on_ok, on_err)

    def archive(self, key, on, on_ok, on_err):
        self.call({"_": "folders.editPeerFolders", "folder_peers": [
            {"_": "inputFolderPeer", "peer": self.input_peer(key), "folder_id": on}]},
            self.with_updates(on_ok), on_err)

    def clear_history(self, key, revoke, keep, on_ok, on_err, top=0):
        """Deletes the messages of a private chat or small group, for the other side too
        (revoke); keep: the chat stays in the list. top: the newest message, for a supergroup
        (only for me there)."""
        if key[0] == "h":
            self.call({"_": "channels.deleteHistory", "channel": self.input_channel(key),
                       "max_id": top}, self.with_updates(on_ok), on_err)
            return

        def ok(res, self=self, key=key, revoke=revoke, keep=keep, on_ok=on_ok, on_err=on_err):
            if res.get("offset", 0) > 0:           # a long one goes in several steps
                self.clear_history(key, revoke, keep, on_ok, on_err)
            else:
                on_ok()
        self.call({"_": "messages.deleteHistory", "just_clear": keep, "revoke": revoke,
                   "peer": self.input_peer(key), "max_id": 0}, ok, on_err)

    def set_pinned_message(self, key, mid, on, on_ok, on_err):
        self.call({"_": "messages.updatePinnedMessage", "unpin": not on, "silent": 1,
                   "peer": self.input_peer(key), "id": mid}, self.with_updates(on_ok), on_err)

    # ------------------------------------------------ my own data

    def my_data(self, on_ok, on_err):
        """{"about", "birthday": (day, month, year or 0) or None}"""
        def ok(res, on_ok=on_ok):
            f = res.get("full_user") or {}
            b = f.get("birthday")
            if b:
                b = (b["day"], b["month"], b.get("year", 0))
            on_ok({"about": f.get("about") or "", "birthday": b})
        self.call({"_": "users.getFullUser", "id": {"_": "inputUserSelf"}}, ok, on_err)

    def save_name(self, first, last, on_ok, on_err):
        def ok(user, self=self, on_ok=on_ok):
            self.add_user(user)
            on_ok()
        self.call({"_": "account.updateProfile", "first_name": text_b(first),
                   "last_name": text_b(last)}, ok, on_err)

    def save_about(self, text, on_ok, on_err):
        self.call({"_": "account.updateProfile", "about": text_b(text)},
                  lambda res, on_ok=on_ok: on_ok(), on_err)

    def save_username(self, name, on_ok, on_err):
        def ok(user, self=self, on_ok=on_ok):
            self.add_user(user)
            on_ok()
        self.call({"_": "account.updateUsername", "username": text_b(name)}, ok, on_err)

    def save_birthday(self, b, on_ok, on_err):
        f = {"_": "account.updateBirthday"}
        if b:
            f["birthday"] = {"_": "birthday", "day": b[0], "month": b[1]}
            if b[2]:
                f["birthday"]["year"] = b[2]
        self.call(f, lambda res, on_ok=on_ok: on_ok(), on_err)

    def drop_photo(self, on_ok, on_err):
        self.call({"_": "photos.updateProfilePhoto", "id": {"_": "inputPhotoEmpty"}},
                  lambda res, on_ok=on_ok: on_ok(), on_err)

    # ------------------------------------------------ devices

    def devices(self, on_ok, on_err):
        """on_ok([authorization], days after which a quiet device is logged out)"""
        self.call({"_": "account.getAuthorizations"},
                  lambda res, on_ok=on_ok: on_ok(res.get("authorizations", []),
                                                 res.get("authorization_ttl_days", 0)), on_err)

    def end_device(self, hash, on_ok, on_err):
        self.call({"_": "account.resetAuthorization", "hash": hash}, on_ok, on_err)

    def end_other_devices(self, on_ok, on_err):
        self.call({"_": "auth.resetAuthorizations"}, on_ok, on_err)

    def device_days(self, n, on_ok, on_err):
        self.call({"_": "account.setAuthorizationTTL", "authorization_ttl_days": n}, on_ok, on_err)

    # ------------------------------------------------ privacy

    def privacy(self, what, on_ok, on_err):
        """on_ok(ALL, CONTACTS or NOBODY, always allowed, never allowed, kept): keys of people,
        and the rules this app has no line for; set_privacy() wants them back."""
        self.call({"_": "account.getPrivacy", "key": {"_": "inputPrivacyKey" + KEYS[what]}},
                  lambda res, self=self, on_ok=on_ok: on_ok(*self.rules_of(res)), on_err)

    def rules_of(self, res):
        level = NOBODY
        yes = []
        no = []
        kept = []
        for r in res.get("rules", []):
            n = r["_"][len("privacyValue"):]
            if n == "AllowAll":
                level = ALL
            elif n == "AllowContacts":
                level = CONTACTS
            elif n == "AllowUsers":
                yes = yes + map(lambda u: "u%d" % u, r["users"])
            elif n == "DisallowUsers":
                no = no + map(lambda u: "u%d" % u, r["users"])
            elif n not in ("DisallowAll", "DisallowContacts"):
                r = r.copy()                     # chats, premium, bots: they stay as they are
                r["_"] = "inputPrivacyValue" + n
                kept.append(r)
        return level, yes, no, kept

    def set_privacy(self, what, level, yes, no, kept, on_ok, on_err):
        rules = kept[:]
        if yes and level != ALL:
            rules.append({"_": "inputPrivacyValueAllowUsers", "users": map(self.input_user, yes)})
        if no and level != NOBODY:
            rules.append({"_": "inputPrivacyValueDisallowUsers", "users": map(self.input_user, no)})
        rules.append({"_": "inputPrivacyValue" + ("AllowAll", "AllowContacts",
                                                  "DisallowAll")[level]})
        self.call({"_": "account.setPrivacy", "key": {"_": "inputPrivacyKey" + KEYS[what]},
                   "rules": rules},
                  lambda res, self=self, on_ok=on_ok: on_ok(*self.rules_of(res)), on_err)

    def blocked(self, on_ok, on_err):
        def ok(res, on_ok=on_ok):
            keys = []
            for b in res.get("blocked", []):
                p = b["peer_id"]
                if p["_"] == "peerUser":
                    keys.append("u%d" % p["user_id"])
            on_ok(keys)
        self.call({"_": "contacts.getBlocked", "offset": 0, "limit": 100}, ok, on_err)

    def block(self, key, on, on_ok, on_err):
        self.call({"_": on and "contacts.block" or "contacts.unblock", "id": self.input_peer(key)},
                  on_ok, on_err)

    def account_days(self, on_ok, on_err):
        self.call({"_": "account.getAccountTTL"},
                  lambda res, on_ok=on_ok: on_ok(res.get("days", 0)), on_err)

    def set_account_days(self, n, on_ok, on_err):
        self.call({"_": "account.setAccountTTL", "ttl": {"_": "accountDaysTTL", "days": n}},
                  on_ok, on_err)

    # ------------------------------------------------ chat folders

    def save_folder(self, d, on_ok, on_err):
        """d: a folder as get_filters() gives it. People and chats this phone has not met keep
        the addresses the server sent for them."""
        f = {"_": d.get("shared") and "dialogFilterChatlist" or "dialogFilter", "id": d["id"],
             "title": {"_": "textWithEntities", "text": text_b(d["title"]), "entities": []}}
        for n in ("emoticon", "color", "has_my_invites"):
            if d.get(n) is not None:
                f[n] = d[n]
        for n in ("pinned_peers", "include_peers", "exclude_peers"):
            if n == "exclude_peers" and d.get("shared"):
                continue
            f[n] = []
            for k in d.get(n, []):
                f[n].append((d.get("peers") or {}).get(k) or self.input_peer(k))
        if not d.get("shared"):
            for n in ("contacts", "non_contacts", "groups", "broadcasts", "bots", "exclude_muted",
                      "exclude_read", "exclude_archived"):
                f[n] = d.get(n, 0)
        self.call({"_": "messages.updateDialogFilter", "id": d["id"], "filter": f}, on_ok, on_err)

    def drop_folder(self, id, on_ok, on_err):
        self.call({"_": "messages.updateDialogFilter", "id": id}, on_ok, on_err)

    def order_folders(self, ids, on_ok, on_err):
        self.call({"_": "messages.updateDialogFiltersOrder", "order": ids}, on_ok, on_err)
