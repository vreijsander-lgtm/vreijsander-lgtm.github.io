"""Na `pygbag --build`: zet de web-build in ../arcade en maak hem geschikt voor de portfolio.

- kopieert index.html, game.tar.gz, game.apk en favicon.png naar ../arcade
- voegt een klein script toe aan arcade/index.html dat:
    * toetsen van de kast (stick/B1/B2) ontvangt via postMessage
    * de "weet je zeker dat je weg wilt?"-popup van pygbag uitzet
Gebruik:  python postbuild.py
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "game", "build", "web")
OUT = os.path.join(HERE, "..", "arcade")

PATCH = r"""<script>
/* portfolio-patch (postbuild.py) */
(function () {
  window.addEventListener("message", function (e) {
    var d = e.data;
    if (!d || d.type !== "arcade-key") return;
    var ev = new KeyboardEvent(d.down ? "keydown" : "keyup",
      {key: d.key, code: d.code, keyCode: d.kc, which: d.kc, bubbles: true, cancelable: true});
    (document.getElementById("canvas") || document).dispatchEvent(ev);
  });
  var n = 0, id = setInterval(function () { window.onbeforeunload = null; if (++n > 60) clearInterval(id); }, 500);
  document.addEventListener("DOMContentLoaded", function () {
    var st = document.createElement("style");
    st.textContent = "html,body{background:#000!important;overflow:hidden}";
    document.head.appendChild(st);
  });
})();
</script>
"""


def main():
    os.makedirs(OUT, exist_ok=True)
    for name in ("game.tar.gz", "game.apk", "favicon.png"):
        shutil.copyfile(os.path.join(BUILD, name), os.path.join(OUT, name))

    with open(os.path.join(BUILD, "index.html"), encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(PATCH + html)
    print("klaar:", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
