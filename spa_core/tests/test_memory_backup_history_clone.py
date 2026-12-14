"""ADR-1271 — ШЕСТАЯ дверь класса усечённого клона: «лежит ли пререквизит связки на origin»
спрашивалось У ТОГО ЖЕ обхода, который пререквизиты и породил.

`scripts/memory_backup.py` — ночной резерв памяти компании (ADR-527, живой через
`scripts/daily_backup.sh`). Единственное, что стои́т между связкой и обещанием «её есть чем
восстановить», — вердикт `prerequisites missing from origin — restore would be incomplete`.
Считался он так: пререквизиты читались из ЗАГОЛОВКА связки, построенной
`--branches --not --remotes=origin` в одноразовом репозитории над складом прод-клона и с
КОПИЕЙ его грефтов, а множество `on_origin` — зовом `rev-list --remotes=origin` в ТОМ ЖЕ
репозитории. Обе стороны происходили из одного обхода одних ссылок по одному графу.

Замеры на живом прод-дереве 2026-12-14:
  * усечение — от ссылок origin достижимо **28 044** коммита в прод-клоне против **29 556**
    в полном зеркале; `rev-list` на усечённом графе выходит кодом **0**, поэтому прежний
    третий исход (`rl.returncode != 0`) усечением НЕ достигался НИКОГДА;
  * круговая сверка — пререквизитов **20**, `prerequisites_not_on_origin` **[]**, и пусто
    оно ПО ПОСТРОЕНИЮ.

Сцены — НАСТОЯЩИЙ git; живой хост не читается ни одним полем, все клоны поднимаются здесь и
подаются ВХОДАМИ. Мерится ИСХОД (поля результата ЗНАЧЕНИЕМ), а не структура исходника.

# FROZEN-DATE-OK: дат в фикстурах нет вовсе — сцена про граф, не про свежесть
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
_SRC = REPO / "scripts" / "memory_backup.py"

ENV = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
       "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _mb():
    spec = importlib.util.spec_from_file_location("memory_backup_under_test", _SRC)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=ENV)


@unittest.skipUnless(shutil.which("git"), "сцена есть НАСТОЯЩИЙ git, подменить его нечем")
class OriginMembershipScene(unittest.TestCase):
    """Один стенд на все сцены: origin с двумя ветками, резервируемый клон, независимые клоны."""

    @classmethod
    def setUpClass(cls):
        cls.mb = _mb()
        cls.box = Path(tempfile.mkdtemp(prefix="spa_mb_hist_"))
        up = cls.up = cls.box / "upstream"
        (up / "src").mkdir(parents=True)
        steps = [git(cls.box, "init", "-q", "-b", "main", str(up))]
        for i in range(3):
            (up / "src" / f"f{i}.py").write_text(str(i), encoding="utf-8")
            steps += [git(up, "add", "-A"), git(up, "commit", "-q", "-m", f"c{i}")]
        cls.main_tip = git(up, "rev-parse", "HEAD").stdout.strip()
        steps += [git(up, "checkout", "-q", "-b", "hidden")]
        (up / "src" / "h.py").write_text("h", encoding="utf-8")
        steps += [git(up, "add", "-A"), git(up, "commit", "-q", "-m", "h1")]
        cls.hidden_tip = git(up, "rev-parse", "HEAD").stdout.strip()
        steps += [git(up, "checkout", "-q", "main")]

        # резервируемый клон: ЗНАЕТ обе ветки origin, и на hidden у него своя работа
        cls.subject = cls.box / "subject"
        steps += [git(cls.box, "clone", "-q", "--no-single-branch", "-b", "main",
                      f"file://{up}", str(cls.subject)),
                  git(cls.subject, "checkout", "-q", "-b", "work", cls.hidden_tip)]
        (cls.subject / "src" / "w.py").write_text("w", encoding="utf-8")
        steps += [git(cls.subject, "add", "-A"), git(cls.subject, "commit", "-q", "-m", "w1")]

        # независимый клон, НЕ отслеживающий hidden: объект h1 у него ЕСТЬ (приехал в свою
        # ветку), но от ссылок origin он НЕДОСТИЖИМ ⇒ честная находка «не на origin»
        cls.indep = cls.box / "indep"
        steps += [git(cls.box, "clone", "-q", "--single-branch", "-b", "main",
                      f"file://{up}", str(cls.indep)),
                  git(cls.indep, "fetch", "-q", "origin", "hidden:refs/heads/hidden_local")]

        # независимый клон, отслеживающий ОБЕ ветки ⇒ настоящий отрицательный: пререквизит НА origin
        cls.indep_all = cls.box / "indep_all"
        steps += [git(cls.box, "clone", "-q", "--no-single-branch", "-b", "main",
                      f"file://{up}", str(cls.indep_all))]

        # усечённый независимый клон: объект ЕСТЬ, граф НЕПОЛОН
        cls.cut = cls.box / "cut"
        steps += [git(cls.box, "clone", "-q", "--depth=1", "-b", "main", f"file://{up}", str(cls.cut)),
                  git(cls.cut, "fetch", "-q", "--depth=1", "origin", cls.hidden_tip)]

        cls.bad = [s for s in steps if s.returncode != 0]
        cls.store = cls.box / "store"
        cls.store.mkdir()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.box, ignore_errors=True)

    def setUp(self):
        if self.bad:
            self.fail(f"сцена не поднялась: git rc={self.bad[0].returncode} "
                      f"{self.bad[0].stderr.strip()[:200]!r} — предпосылка НЕ ОБЕСПЕЧЕНА")

    # ---- предпосылки сцены мерятся ТАМ, ГДЕ ДЕРЖАТСЯ ------------------------------------
    def test_scene_reproduces_the_subject_the_circular_clone_sees_nothing(self):
        """Круговой ответ ВОСПРОИЗВЕДЁН: резервируемый клон числит h1 «на origin», независимый — нет."""
        circular = git(self.subject, "rev-list", "--remotes=origin")
        self.assertEqual(circular.returncode, 0, circular.stderr)
        self.assertIn(self.hidden_tip, circular.stdout.split(),
                      "предпосылка: клон, породивший пререквизит, обязан числить его «на origin» — "
                      "без этого сцена не несёт fail-OPEN и мутация «спрашивать себя» выжила бы")
        indep = git(self.indep, "rev-list", "--remotes=origin")
        self.assertEqual(indep.returncode, 0, indep.stderr)
        self.assertNotIn(self.hidden_tip, indep.stdout.split(),
                         "предпосылка: независимый клон обязан НЕ числить h1 на origin")
        self.assertEqual(git(self.indep, "cat-file", "-e", f"{self.hidden_tip}^{{commit}}").returncode, 0,
                         "предпосылка: объект у независимого клона ЕСТЬ — иначе исход был бы "
                         "«не измерено», а не находка")
        self.assertEqual(git(self.cut, "rev-parse", "--is-shallow-repository").stdout.strip(), "true",
                         "предпосылка: усечённый клон сцены обязан быть усечён")
        self.assertEqual(git(self.indep, "rev-parse", "--is-shallow-repository").stdout.strip(), "false",
                         "предпосылка: независимый клон сцены обязан быть полным")

    # ---- исходы -------------------------------------------------------------------------
    def test_capable_independent_clone_names_the_missing_prerequisite(self):
        m = self.mb.origin_membership([self.hidden_tip], self.subject, clones=[self.indep])
        self.assertEqual(m["state"], "measured", m)
        self.assertEqual(m["not_on_origin"], [self.hidden_tip], m)
        self.assertEqual(m["on_origin"], [], m)
        self.assertEqual(m["asked"], self.indep.name,
                         "ВЫБОР клона обязан быть НАПЕЧАТАН: молча подставить чужой граф хуже ошибки")

    def test_prerequisite_on_origin_is_the_true_negative(self):
        """Обратная половина: способный клон, у которого пререквизит НА origin ⇒ находки нет."""
        m = self.mb.origin_membership([self.hidden_tip], self.subject, clones=[self.indep_all])
        self.assertEqual(m["state"], "measured", m)
        self.assertEqual(m["not_on_origin"], [], m)
        self.assertEqual(m["on_origin"], [self.hidden_tip], m)
        self.assertEqual(m["asked"], self.indep_all.name, m)

    def test_truncated_independent_clone_is_a_third_outcome_not_an_answer(self):
        m = self.mb.origin_membership([self.hidden_tip], self.subject, clones=[self.cut])
        self.assertEqual(m["state"], "unmeasured", m)
        self.assertIsNone(m["not_on_origin"],
                          "НЕ ИЗМЕРЕНО обязано нести None: [] совпало бы с «измерено и равно нулю» "
                          "и вернуло бы тот же fail-OPEN с другой стороны (инв. #17)")
        self.assertTrue((m["reason"] or "").strip(), "третий исход без ПРИЧИНЫ исходом не является")
        self.assertIn(self.cut.name, m["reason"], m)

    def test_no_capable_clone_at_all_is_unmeasured_with_a_reason(self):
        m = self.mb.origin_membership([self.hidden_tip], self.subject,
                                      clones=[self.box / "__absent__"])
        self.assertEqual(m["state"], "unmeasured", m)
        self.assertIsNone(m["not_on_origin"], m)
        self.assertIsNone(m["asked"], "способного клона нет — имени графа быть не может")
        self.assertTrue((m["reason"] or "").strip(), m)

    def test_the_backed_up_clone_is_never_its_own_witness(self):
        """Круговой клон вычёркивается из кандидатов, и остаток пуст ⇒ НЕ ИЗМЕРЕНО с причиной."""
        m = self.mb.origin_membership([self.hidden_tip], self.subject, clones=[self.subject])
        self.assertEqual(m["state"], "unmeasured", m)
        self.assertIsNone(m["not_on_origin"], m)
        self.assertIn("КРУГОВОЙ", m["reason"] or "", m)
        self.assertEqual(self.mb._history_candidates(self.subject, [self.subject, self.indep]),
                         [self.indep.resolve()],
                         "вычёркивается РОВНО резервируемый клон, остальные остаются")

    def test_a_clone_that_does_not_know_the_prerequisite_answers_about_another_origin(self):
        """Второй конец вопроса: полный клон БЕЗ объекта пререквизита отвергается, а не отвечает."""
        bare = self.box / "stranger"
        rc = git(self.box, "init", "-q", "-b", "main", str(bare))
        self.assertEqual(rc.returncode, 0, rc.stderr)
        (bare / "x.py").write_text("x", encoding="utf-8")
        for a in (("add", "-A"), ("commit", "-q", "-m", "x")):
            self.assertEqual(git(bare, *a).returncode, 0)
        m = self.mb.origin_membership([self.hidden_tip], self.subject, clones=[bare])
        self.assertEqual(m["state"], "unmeasured", m)
        self.assertIsNone(m["not_on_origin"], m)
        self.assertIn(self.hidden_tip[:12], m["reason"] or "",
                      "причина обязана НАЗВАТЬ коммит, которого клон не знает: «не на origin» и "
                      "«клон отстал» по графу НЕРАЗЛИЧИМЫ")

    def test_a_refused_rev_list_is_unmeasured_not_an_empty_set(self):
        """Клон НАЗВАН, но обход origin ОТКАЗАЛ ⇒ НЕ ИЗМЕРЕНО с причиной, а не пустое множество."""
        def broken(cwd, *args, **kw):
            if args and args[0] == "rev-list":
                return subprocess.CompletedProcess(args, 1, "", "fatal: bad object")
            return git(cwd, *args)

        m = self.mb.origin_membership([self.hidden_tip], self.subject,
                                      clones=[self.indep], git=broken)
        self.assertEqual(m["state"], "unmeasured", m)
        self.assertIsNone(m["not_on_origin"],
                          "отказ обхода обязан дать None: пустое множество объявило бы ВСЕ "
                          "пререквизиты пропавшими либо все найденными — в зависимости от знака")
        self.assertEqual(m["asked"], self.indep.name,
                         "клон был НАЗВАН до отказа — имя обязано остаться в отчёте")
        self.assertIn("bad object", m["reason"] or "", m)

    def test_zero_by_identity_does_not_ask_the_graph_at_all(self):
        m = self.mb.origin_membership([], self.subject, clones=[self.indep])
        self.assertEqual(m["state"], "no_prerequisites", m)
        self.assertEqual(m["not_on_origin"], [],
                         "ноль ПО ПОСТРОЕНИЮ есть ЗАМЕР, а не «не измерено»")
        self.assertIsNone(m["asked"], "графа при нуле по построению не спрашивают вовсе")
        self.assertTrue((m["note"] or "").strip(), m)

    def test_every_prerequisite_reaches_the_capability_door(self):
        """Концы вопроса передаются ВСЕ той же двери: клон, знающий часть, отвергается."""
        self.mb._repo_on_path()
        from spa_core.owner_queue import origin_view as ov
        seen = {}

        def spy(cands, base_sha, also=()):
            seen["base"] = base_sha
            seen["also"] = tuple(also)
            return Path(self.indep_all), ()

        real = ov.pick_history_clone
        ov.pick_history_clone = spy
        try:
            self.mb.origin_membership([self.hidden_tip, self.main_tip], self.subject,
                                      clones=[self.indep_all])
        finally:
            ov.pick_history_clone = real
        self.assertEqual(seen.get("base"), self.hidden_tip, seen)
        self.assertEqual(seen.get("also"), (self.main_tip,),
                         "второй и дальше концы обязаны уехать в ту же дверь аргументом `also`")

    def test_the_capability_door_is_called_inside_the_measuring_function(self):
        """Зов двери стои́т В САМОЙ функции: делегирование прячет долг от переписи одного хопа."""
        import ast as _ast
        tree = _ast.parse(_SRC.read_text(encoding="utf-8"))
        fn = next((n for n in _ast.walk(tree)
                   if isinstance(n, _ast.FunctionDef) and n.name == "origin_membership"), None)
        self.assertIsNotNone(fn, "функции origin_membership в приборе нет")
        called = {n.func.id for n in _ast.walk(fn)
                  if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Name)}
        self.assertIn("pick_history_clone", called,
                      "дверь способности обязана быть ПОЗВАНА внутри самой меры, а не за "
                      "помощником: перепись класса видит ОДИН хоп и долг бы не нашла")
        imported = {a.name for n in _ast.walk(fn) if isinstance(n, _ast.ImportFrom)
                    for a in n.names}
        self.assertIn("pick_history_clone", imported,
                      "имя у зова обязано приходить ВВОЗОМ канонической двери, а не откуда-нибудь")
        # «Та же ли реализация» отвечает только тождество, и в AST его форма — ОТСУТСТВИЕ
        # пересвязки: имя, присвоенное внутри меры, может звать что угодно, а зов по нему
        # выглядит как зов двери (урок #1385 — мутант завёл свою `def` с тем же именем).
        rebound = {t.id for n in _ast.walk(fn) if isinstance(n, _ast.Assign)
                   for t in n.targets if isinstance(t, _ast.Name)}
        self.assertNotIn("pick_history_clone", rebound,
                         "имя двери ПЕРЕСВЯЗАНО внутри меры — зов по нему уходит в местную "
                         "подмену, а читатель видит зов канонической двери")

    # ---- проводка -------------------------------------------------------------------------
    def test_bundle_local_refs_wires_the_seam_and_refuses_on_a_measured_finding(self):
        res = self.mb.bundle_local_refs("spa_local_branches", self.subject, self.store,
                                        history_clones=[self.indep])
        self.assertTrue(res.get("prerequisites"), res)
        self.assertIn(self.hidden_tip, res["prerequisites"],
                      "предпосылка проводки: h1 обязан быть пререквизитом связки")
        self.assertEqual(res.get("origin_membership"), "measured", res)
        self.assertEqual(res.get("origin_membership_asked"), self.indep.name, res)
        self.assertEqual(res.get("prerequisites_not_on_origin"), [self.hidden_tip], res)
        self.assertFalse(res.get("ok"), "измеренная находка обязана ронять резерв")
        self.assertIn("restore would be incomplete", res.get("error") or "", res)

    def test_bundle_local_refs_does_not_fail_the_backup_on_unmeasured(self):
        """НЕ ИЗМЕРЕНО — НАЗВАННЫЙ выбор: связка проверена, а отказ краснел бы на ВЕРНОМ состоянии."""
        store2 = self.box / "store2"
        store2.mkdir(exist_ok=True)
        res = self.mb.bundle_local_refs("spa_local_branches", self.subject, store2,
                                        history_clones=[self.cut])
        self.assertEqual(res.get("origin_membership"), "unmeasured", res)
        self.assertIsNone(res.get("prerequisites_not_on_origin"), res)
        self.assertTrue((res.get("origin_membership_reason") or "").strip(), res)
        self.assertTrue(res.get("ok"), "НЕ ИЗМЕРЕНО резерв не роняет — это названный выбор")
        self.assertIsNone(res.get("error"), res)

    def test_declared_default_clone_order_is_resolved_at_call_time(self):
        """Умолчание ОБЪЯВЛЕНО и разрешается В МОМЕНТ ЗОВА, иначе сцена читала бы ЖИВОЙ хост."""
        declared = tuple(self.mb._declared_history_clones())
        self.assertTrue(declared, "порядок клонов обязан быть ОБЪЯВЛЕН")
        self.assertNotIn(self.mb.SPA, declared,
                         "резервируемый клон в объявленном порядке стоять не может — его ответ круговой")
        real_home = self.mb.HOME
        try:
            self.mb.HOME = self.box
            self.assertEqual(tuple(self.mb._declared_history_clones()),
                             (self.box / "Documents" / "SPA_mirror",),
                             "порядок, вычисленный на ИМПОРТЕ, заставил бы сцену спрашивать живой хост")
        finally:
            self.mb.HOME = real_home
        self.assertEqual(tuple(self.mb._declared_history_clones()), declared,
                         "возврат HOME обязан вернуть и объявленный порядок")


if __name__ == "__main__":
    unittest.main()
