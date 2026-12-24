"""Offline test for E14c (needs test_e14b.py next to it)."""
import json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_e14b as T
def t_e14c_fake():
    d = tempfile.mkdtemp(); cwd = os.getcwd()
    try:
        for f in T.FILES + ("pipeline_e14c.py",): shutil.copy(os.path.join(HERE, f), d)
        T.spec_json(d); os.chdir(d); E = T.load_in(d); E.B.FAKE = T.fake_factory(); sys.argv = ["pipeline_e14b.py", "--seeds", "4"]; E.main()
        sys.modules.pop("pipeline_e14c", None); import pipeline_e14c as C
        E.B.OUT, E.B.PDIR = "e14c_runs", "pipeline_e14c"
        sys.argv = ["pipeline_e14c.py", "--seeds", "6"]; C.main()
        rep = open("REPORT_E14C.md").read()
        assert "FINAL: the pre-registered rule applies" in rep and "CONFIRMED" in rep and "Pooled with E14b busy seeds" in rep and "n=10" in rep, rep
        assert os.path.exists("protocol_e14c.json") and os.path.exists("pipeline_e14c/done.txt")
        P = json.load(open("protocol_e14c.json")); assert P["seeds"] == [6004, 6009] and P["level"] == "busy" and P["arms"] == ["va_g", "act_sb", "v4"]
        runs = sum(len(fs) for _, _, fs in os.walk("e14c_runs") if fs); assert runs == 18, runs
        before = open("REPORT_E14C.md").read(); sys.argv = ["pipeline_e14c.py", "--report-only"]; C.main(); assert open("REPORT_E14C.md").read() == before
        open("protocol_e14c.json", "a").write(" ")
        try: sys.argv = ["pipeline_e14c.py", "--seeds", "6"]; C.main(); assert False
        except SystemExit as e: assert "differs" in str(e)
    finally:
        os.chdir(cwd); T.unload(d); sys.modules.pop("pipeline_e14c", None); shutil.rmtree(d, ignore_errors=True)
if __name__ == "__main__":
    t_e14c_fake(); print("ALL 1 TESTS PASSED")
