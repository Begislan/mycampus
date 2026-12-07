import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Board, Card


def jpost(client, url, data, method="post"):
    return getattr(client, method)(url, data=json.dumps(data), content_type="application/json")


class BoardFlowTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("teacher", password="pw-12345678")
        self.board = Board.objects.create(title="Урок 5", owner=self.owner)
        self.board.add_default_columns()
        self.col1, self.col2, _ = list(self.board.columns.all())
        self.code = self.board.code

    def join(self, name="Иванов Иван Иванович"):
        c = Client(enforce_csrf_checks=False)
        r = c.post(reverse("enter_board", args=[self.code]), {"name": name})
        self.assertEqual(r.status_code, 302)
        return c

    def url(self, name, *extra):
        return reverse(name, args=[self.code, *extra])

    def test_join_by_code_is_case_insensitive(self):
        c = Client()
        r = c.post(reverse("join"), {"code": self.code.lower()})
        self.assertRedirects(r, reverse("board", args=[self.code]), fetch_redirect_response=False)

    def test_wrong_code_returns_home(self):
        r = Client().post(reverse("join"), {"code": "ZZZZZZ"})
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)

    def test_name_requires_two_words(self):
        r = Client().post(reverse("enter_board", args=[self.code]), {"name": "Иванов"})
        self.assertEqual(r.status_code, 400)

    def test_api_requires_joining_first(self):
        r = Client().get(self.url("api_state"))
        self.assertEqual(r.status_code, 403)
        r = jpost(Client(), self.url("api_cards"), {"column": self.col1.id, "text": "x"})
        self.assertEqual(r.status_code, 403)

    def test_add_card_and_mine_flag(self):
        a, b = self.join("Петров Пётр"), self.join("Сидорова Анна")
        r = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "  Моя идея  "})
        self.assertEqual(r.status_code, 201)
        card = r.json()["cards"][0]
        self.assertEqual((card["text"], card["author"], card["mine"]), ("Моя идея", "Петров Пётр", True))
        seen_by_b = b.get(self.url("api_state")).json()["cards"][0]
        self.assertFalse(seen_by_b["mine"])
        self.assertNotIn("author_token", json.dumps(b.get(self.url("api_state")).json()))

    def test_only_author_can_edit_or_move(self):
        a, b = self.join("Петров Пётр"), self.join("Сидорова Анна")
        cid = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "Моя"}).json()["cards"][0]["id"]
        url = self.url("api_card", cid)
        self.assertEqual(jpost(b, url, {"text": "взлом"}, "patch").status_code, 403)
        self.assertEqual(jpost(b, url, {"column": self.col2.id}, "patch").status_code, 403)
        self.assertEqual(b.delete(url).status_code, 403)
        self.assertEqual(Card.objects.get(pk=cid).text, "Моя")
        self.assertEqual(jpost(a, url, {"text": "Новая", "column": self.col2.id}, "patch").status_code, 200)
        card = Card.objects.get(pk=cid)
        self.assertEqual((card.text, card.column_id), ("Новая", self.col2.id))
        self.assertEqual(a.delete(url).status_code, 200)
        self.assertFalse(Card.objects.filter(pk=cid).exists())

    def test_same_name_other_browser_is_not_the_author(self):
        a, b = self.join("Петров Пётр"), self.join("Петров Пётр")
        cid = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "Моя"}).json()["cards"][0]["id"]
        self.assertEqual(jpost(b, self.url("api_card", cid), {"text": "x"}, "patch").status_code, 403)

    def test_author_keeps_rights_after_renaming(self):
        a = self.join("Петров Пётр")
        cid = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "Моя"}).json()["cards"][0]["id"]
        a.post(reverse("enter_board", args=[self.code]), {"name": "Петров Пётр Петрович"})
        self.assertEqual(jpost(a, self.url("api_card", cid), {"text": "Ещё"}, "patch").status_code, 200)

    def test_organizer_can_delete_but_not_edit_foreign_card(self):
        a = self.join("Петров Пётр")
        cid = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "Чужая"}).json()["cards"][0]["id"]
        t = Client()
        t.login(username="teacher", password="pw-12345678")
        t.post(reverse("enter_board", args=[self.code]), {"name": "Учитель Главный"})
        self.assertEqual(jpost(t, self.url("api_card", cid), {"text": "x"}, "patch").status_code, 403)
        self.assertEqual(t.delete(self.url("api_card", cid)).status_code, 200)

    def test_settings_only_for_organizer(self):
        a = self.join()
        r = jpost(a, self.url("api_settings"), {"title": "X", "columns": [{"title": "A"}]})
        self.assertEqual(r.status_code, 403)
        t = Client()
        t.login(username="teacher", password="pw-12345678")
        t.post(reverse("enter_board", args=[self.code]), {"name": "Учитель Главный"})
        cols = [{"id": self.col1.id, "title": "Первая"}, {"id": None, "title": "Новая"}]
        r = jpost(t, self.url("api_settings"), {"title": "Новое имя", "columns": cols})
        self.assertEqual(r.status_code, 200)
        self.board.refresh_from_db()
        self.assertEqual(self.board.title, "Новое имя")
        self.assertEqual([c.title for c in self.board.columns.all()], ["Первая", "Новая"])

    def test_cannot_drop_column_with_cards(self):
        a = self.join()
        jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "x"})
        t = Client()
        t.login(username="teacher", password="pw-12345678")
        t.post(reverse("enter_board", args=[self.code]), {"name": "Учитель Главный"})
        r = jpost(t, self.url("api_settings"), {"title": "T", "columns": [{"id": self.col2.id, "title": "Только вторая"}]})
        self.assertEqual(r.status_code, 400)

    def test_card_from_other_board_is_unreachable(self):
        other = Board.objects.create(title="Чужая", owner=self.owner)
        other.add_default_columns()
        a = self.join()
        r = jpost(a, self.url("api_cards"), {"column": other.columns.first().id, "text": "x"})
        self.assertEqual(r.status_code, 400)

    def test_qr_is_svg(self):
        r = Client().get(self.url("qr"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/svg+xml")
        self.assertIn(b"<svg", r.content)

    def test_create_board_requires_login(self):
        r = Client().post(reverse("create_board"), {"title": "X"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])
        t = Client()
        t.login(username="teacher", password="pw-12345678")
        r = t.post(reverse("create_board"), {"title": "Проект"})
        board = Board.objects.get(title="Проект")
        self.assertEqual(board.columns.count(), 3)
        self.assertRedirects(r, reverse("board", args=[board.code]), fetch_redirect_response=False)

    def test_csrf_is_enforced_on_api(self):
        a = Client(enforce_csrf_checks=True)
        a.post(reverse("enter_board", args=[self.code]), {"name": "Петров Пётр"})
        r = jpost(a, self.url("api_cards"), {"column": self.col1.id, "text": "x"})
        self.assertEqual(r.status_code, 403)
