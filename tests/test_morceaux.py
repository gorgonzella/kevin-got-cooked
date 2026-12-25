"""Envoi en morceaux (connexion lente du PC), recollés sur GitHub ; YouTube seulement à son créneau."""
import os
from datetime import datetime, timezone

from robot import hebergement
from robot.hebergement import HebergeurGitHub
from robot.etat import VALIDE
from test_story import FauxBuffer, FauxHeberg
from test_youtube import monde  # noqa: F401


class Memoire(HebergeurGitHub):
    def __init__(self): self.f, self.pannes = {}, 0
    def lister(self): return [{"id": n, "name": n, "size": len(c), "state": "uploaded"} for n, c in self.f.items()]
    def supprimer(self, i): self.f.pop(i, None)
    def telecharger(self, i, d): d.write_bytes(self.f[i]); return d
    def deposer(self, chemin, nom=None, remplacer=True):
        if self.pannes: self.pannes -= 1; raise hebergement.ErreurHebergement("408")
        self.f[nom or chemin.name] = chemin.read_bytes()


def test_aller_retour(tmp_path, monkeypatch):
    monkeypatch.setattr(hebergement.time, "sleep", lambda s: None)
    contenu = os.urandom(hebergement.MORCEAU * 3 + 123)
    v = tmp_path / "EP001.mp4"; v.write_bytes(contenu)
    h = Memoire(); h.pannes = 2
    h.deposer_en_morceaux(v)
    assert sorted(h.f) == [f"EP001.mp4.m0{i}-04" for i in range(1, 5)]
    manque = h.f.pop("EP001.mp4.m03-04")
    assert h.recoller(tmp_path / "r") == [] and len(h.f) == 3        # incomplet : on attend
    h.f["EP001.mp4.m03-04"] = manque
    assert h.recoller(tmp_path / "r") == ["EP001.mp4"]
    assert h.f == {"EP001.mp4": contenu}
    assert list((tmp_path / "r").iterdir()) == [] and [p.name for p in tmp_path.glob("*.m*-*")] == []


def test_youtube_seulement_a_son_creneau(monde):
    o, s, t = monde
    t[0] = datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)
    b = FauxBuffer(); o._publieurs = {p: b for p in ("youtube", "tiktok", "instagram")}; o._heberg = FauxHeberg([])
    o.conf["publication"]["youtube_creneaux"] = ["01:00"]
    o.etat.episodes.clear()
    for cle, creneau in (("EP001", "2026-12-26T20:00:00+00:00"), ("EP002", "2026-12-27T00:00:00+00:00")):   # 21 h et 1 h à Paris
        o.etat.episodes[cle] = {"statut": VALIDE, "creneau": creneau, "meta": {"titre": "T", "hashtags": []}, "message_id": 1,
                                "video_url": "https://x/v.mp4", "programme": {}}
    o.publier_valides()
    assert set(o.etat.episodes["EP001"]["programme"]) == {"tiktok", "instagram"}
    assert set(o.etat.episodes["EP002"]["programme"]) == {"youtube", "tiktok", "instagram"}
    assert o.etat.episodes["EP001"]["statut"] == "programme"
