import os
import re
import glob
import shutil
import hashlib
from jinja2 import Environment, FileSystemLoader

try:
    import yaml
except ImportError:
    yaml = None

try:
    import markdown
except ImportError:
    markdown = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def simple_yaml_load(text):
    data = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip().strip('"').strip("'")
        data[k.strip()] = v
    return data

def load_config():
    with open(os.path.join(BASE_DIR, "config.yaml"), "r", encoding="utf-8") as f:
        raw = f.read()
    return yaml.safe_load(raw) if yaml else simple_yaml_load(raw)

def parse_frontmatter(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    if match:
        meta_raw = match.group(1)
        meta = (yaml.safe_load(meta_raw) if yaml else simple_yaml_load(meta_raw)) or {}
        body = match.group(2).strip()
        return meta, body
    return {}, content.strip()

def render_markdown(text):
    if markdown:
        return markdown.markdown(text)
    lines = []
    for line in text.splitlines():
        if line.startswith("### "):
            lines.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("## "):
            lines.append(f"<h2>{line[3:]}</h2>")
        elif line.startswith("- "):
            lines.append(f"<p>・{line[2:]}</p>")
        elif line.strip():
            lines.append(f"<p>{line}</p>")
    return "\n".join(lines)

def convert_ruby(text):
    text = re.sub(r"[｜\|]([^《\n]+)《([^》\n]+)》", r"<ruby>\1<rt>\2</rt></ruby>", text)
    text = re.sub(r"([一-龠々〆ヵヶ]+)《([^》\n]+)》", r"<ruby>\1<rt>\2</rt></ruby>", text)
    return text

def build():
    config = load_config()
    passphrase = str(config.get("passphrase", "イナズマ")).strip()
    sha256_hash = hashlib.sha256(passphrase.encode("utf-8")).hexdigest()
    secret_dir_name = "s_" + sha256_hash[:16]
    secret_dir_path = os.path.join(BASE_DIR, secret_dir_name)

    for item in os.listdir(BASE_DIR):
        if item.startswith("s_") and item != secret_dir_name and os.path.isdir(os.path.join(BASE_DIR, item)):
            shutil.rmtree(os.path.join(BASE_DIR, item))

    os.makedirs(os.path.join(BASE_DIR, "js"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "blog"), exist_ok=True)
    os.makedirs(os.path.join(secret_dir_path, "novels"), exist_ok=True)

    with open(os.path.join(BASE_DIR, "js", "gate.js"), "w", encoding="utf-8") as f:
        f.write(f"""const TARGET_HASH = "{sha256_hash}";

async function sha256(text) {{
  const encoder = new TextEncoder();
  const data = encoder.encode(text.trim());
  const hashBuffer = await crypto.subtle.digest("SHA-256", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map(b => b.toString(16).padStart(2, "0")).join("");
}}

function toggleGate() {{
  const gate = document.getElementById("secretGate");
  if (gate) {{
    gate.classList.toggle("open");
    const input = document.getElementById("passInput");
    if (gate.classList.contains("open") && input) input.focus();
  }}
}}

async function checkPassphrase(event) {{
  if (event) event.preventDefault();
  const input = document.getElementById("passInput");
  const errorEl = document.getElementById("gateError");
  if (!input) return;

  const val = input.value;
  if (!val) {{
    errorEl.textContent = "合言葉を入力してください。";
    return;
  }}

  const hashed = await sha256(val);
  if (hashed === TARGET_HASH) {{
    const dirName = "s_" + hashed.slice(0, 16);
    window.location.href = `./${{dirName}}/index.html`;
  }} else {{
    errorEl.textContent = "合言葉が違うようです。";
    input.value = "";
  }}
}}
""")

    with open(os.path.join(BASE_DIR, "js", "main.js"), "w", encoding="utf-8") as f:
        f.write(f"""const DEFAULT_LAST_NAME = "{config.get('default_last_name', '柊')}";
const DEFAULT_FIRST_NAME = "{config.get('default_first_name', '凪咲')}";

function getNames() {{
  return {{
    lastName: localStorage.getItem("dream_last_name") || DEFAULT_LAST_NAME,
    firstName: localStorage.getItem("dream_first_name") || DEFAULT_FIRST_NAME
  }};
}}

function initNameForm() {{
  const lastInput = document.getElementById("lastNameInput");
  const firstInput = document.getElementById("firstNameInput");
  const statusEl = document.getElementById("nameStatus");
  if (!lastInput || !firstInput) return;

  const names = getNames();
  lastInput.value = names.lastName;
  firstInput.value = names.firstName;

  const form = document.getElementById("nameForm");
  if (form) {{
    form.addEventListener("submit", (e) => {{
      e.preventDefault();
      const l = lastInput.value.trim() || DEFAULT_LAST_NAME;
      const f = firstInput.value.trim() || DEFAULT_FIRST_NAME;
      localStorage.setItem("dream_last_name", l);
      localStorage.setItem("dream_first_name", f);
      if (statusEl) {{
        statusEl.textContent = `「${{l}} ${{f}}」で保存しました。`;
        setTimeout(() => {{ statusEl.textContent = ""; }}, 3000);
      }}
    }});
  }}
}}

function resetNames() {{
  localStorage.removeItem("dream_last_name");
  localStorage.removeItem("dream_first_name");
  const lastInput = document.getElementById("lastNameInput");
  const firstInput = document.getElementById("firstNameInput");
  const statusEl = document.getElementById("nameStatus");
  if (lastInput) lastInput.value = DEFAULT_LAST_NAME;
  if (firstInput) firstInput.value = DEFAULT_FIRST_NAME;
  if (statusEl) {{
    statusEl.textContent = "デフォルト名に戻しました。";
    setTimeout(() => {{ statusEl.textContent = ""; }}, 3000);
  }}
}}

function applyNameConversion() {{
  const novelEl = document.getElementById("novelBody");
  if (!novelEl) return;
  const {{ lastName, firstName }} = getNames();
  let html = novelEl.innerHTML.replace(/^\\n+/, "");
  html = html.split("{{" + "苗字" + "}}").join(lastName);
  html = html.split("{{" + "名前" + "}}").join(firstName);
  novelEl.innerHTML = html;
}}

function saveBookmark() {{
  const titleEl = document.getElementById("novelTitle");
  const title = titleEl ? titleEl.textContent : document.title;
  const bookmark = {{
    url: window.location.pathname,
    title: title,
    scrollY: window.scrollY,
    savedAt: new Date().toLocaleString("ja-JP")
  }};
  localStorage.setItem("dream_bookmark", JSON.stringify(bookmark));
  const msgEl = document.getElementById("bookmarkMsg");
  if (msgEl) {{
    msgEl.textContent = "しおりを挟みました。";
    setTimeout(() => {{ msgEl.textContent = ""; }}, 3000);
  }}
}}

function renderBookmarkInfo() {{
  const area = document.getElementById("bookmarkArea");
  if (!area) return;
  const raw = localStorage.getItem("dream_bookmark");
  if (!raw) {{
    area.innerHTML = '<span class="article-date">現在しおりは挟まれていません。</span>';
    return;
  }}
  try {{
    const bm = JSON.parse(raw);
    area.innerHTML = `
      <div>前回の続き：<a href="${{bm.url}}?resume=1">${{bm.title}}</a></div>
      <div class="article-date" style="margin-top:4px;">保存日時：${{bm.savedAt}}</div>
    `;
  }} catch (e) {{
    area.innerHTML = '<span class="article-date">しおりの読み込みに失敗しました。</span>';
  }}
}}

function restoreScrollIfNeeded() {{
  const params = new URLSearchParams(window.location.search);
  if (params.get("resume") === "1") {{
    const raw = localStorage.getItem("dream_bookmark");
    if (raw) {{
      try {{
        const bm = JSON.parse(raw);
        if (bm.scrollY) {{
          setTimeout(() => {{
            window.scrollTo({{ top: bm.scrollY, behavior: "smooth" }});
          }}, 150);
        }}
      }} catch (e) {{}}
    }}
  }}
}}

document.addEventListener("DOMContentLoaded", () => {{
  initNameForm();
  applyNameConversion();
  renderBookmarkInfo();
  restoreScrollIfNeeded();
}});
""")

    with open(os.path.join(BASE_DIR, "js", "counter.js"), "w", encoding="utf-8") as f:
        f.write(f"""const GAS_API_URL = "{config.get('gas_api_url', '')}";

const CLAP_MESSAGES = [
  "拍手ありがとうございます！励みになります。",
  "読んでくださってありがとうございます。",
  "拍手感謝です！また更新頑張ります。",
  "ありがとうございます！ゆっくりしていってください。"
];

async function initCounter() {{
  const counterEl = document.getElementById("accessCounter");
  if (!counterEl) return;

  if (!GAS_API_URL) {{
    let localCount = parseInt(localStorage.getItem("preview_counter") || "1", 10);
    counterEl.textContent = String(localCount).padStart(6, "0");
    localStorage.setItem("preview_counter", String(localCount + 1));
    return;
  }}

  try {{
    const res = await fetch(`${{GAS_API_URL}}?action=visit`);
    const data = await res.json();
    if (data && typeof data.count !== "undefined") {{
      counterEl.textContent = String(data.count).padStart(6, "0");
    }}
  }} catch (e) {{
    counterEl.textContent = "------";
  }}
}}

async function sendClap(targetId = "main") {{
  const msgEl = document.getElementById("clapMsg");
  const countEl = document.getElementById("clapCount");
  const randomMsg = CLAP_MESSAGES[Math.floor(Math.random() * CLAP_MESSAGES.length)];

  if (msgEl) msgEl.textContent = randomMsg;

  if (!GAS_API_URL) {{
    let localClap = parseInt(localStorage.getItem(`preview_clap_${{targetId}}`) || "0", 10) + 1;
    localStorage.setItem(`preview_clap_${{targetId}}`, String(localClap));
    if (countEl) countEl.textContent = `(${{localClap}})`;
    return;
  }}

  try {{
    const res = await fetch(GAS_API_URL, {{
      method: "POST",
      body: JSON.stringify({{ action: "clap", target: targetId }})
    }});
    const data = await res.json();
    if (countEl && data && typeof data.claps !== "undefined") {{
      countEl.textContent = `(${{data.claps}})`;
    }}
  }} catch (e) {{}}
}}

document.addEventListener("DOMContentLoaded", () => {{
  initCounter();
}});
""")

    env = Environment(loader=FileSystemLoader(os.path.join(BASE_DIR, "templates")))

    # ブログ記事生成
    blog_files = sorted(glob.glob(os.path.join(BASE_DIR, "drafts", "blog", "*.*")), reverse=True)
    posts = []
    for idx, filepath in enumerate(blog_files, start=1):
        meta, body = parse_frontmatter(filepath)
        body_html = render_markdown(body)
        if BeautifulSoup:
            plain_text = BeautifulSoup(body_html, "html.parser").get_text().strip()
        else:
            plain_text = re.sub(r"<[^>]+>", "", body_html).strip()
        summary = meta.get("summary") or (plain_text[:70] + "..." if len(plain_text) > 70 else plain_text)
        filename = f"post{idx:02d}.html"
        post_data = {
            "title": meta.get("title", "無題の記事"),
            "date": str(meta.get("date", "")),
            "summary": summary,
            "body_html": body_html,
            "filename": filename
        }
        posts.append(post_data)

        tpl = env.get_template("blog_post.html")
        with open(os.path.join(BASE_DIR, "blog", filename), "w", encoding="utf-8") as out:
            out.write(tpl.render(config=config, post=post_data))

    blog_idx_tpl = env.get_template("blog_index.html")
    with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as out:
        out.write(blog_idx_tpl.render(config=config, posts=posts))

    # 夢小説生成
    novel_files = sorted(glob.glob(os.path.join(BASE_DIR, "drafts", "novels", "*.*")))
    novels = []
    for idx, filepath in enumerate(novel_files, start=1):
        meta, body = parse_frontmatter(filepath)
        body_ruby = convert_ruby(body)
        clean_text = re.sub(r"[｜\|]|《[^》]+》|\s+", "", body)
        char_count = len(clean_text)
        read_minutes = max(1, round(char_count / 500))
        afterword_raw = meta.get("afterword", "")
        afterword_html = render_markdown(afterword_raw) if afterword_raw else ""

        filename = f"story{idx:02d}.html"
        novels.append({
            "slug": f"story{idx:02d}",
            "title": meta.get("title", f"第{idx}話"),
            "date": str(meta.get("date", "")),
            "category": meta.get("category", "短編"),
            "char_count": char_count,
            "read_minutes": read_minutes,
            "body_html": body_ruby,
            "afterword_html": afterword_html,
            "filename": filename,
            "prev_file": None,
            "next_file": None
        })

    for i in range(len(novels)):
        if i > 0:
            novels[i]["prev_file"] = novels[i - 1]["filename"]
        if i < len(novels) - 1:
            novels[i]["next_file"] = novels[i + 1]["filename"]

    novel_tpl = env.get_template("novel_page.html")
    for novel in novels:
        with open(os.path.join(secret_dir_path, "novels", novel["filename"]), "w", encoding="utf-8") as out:
            out.write(novel_tpl.render(config=config, novel=novel))

    sec_idx_tpl = env.get_template("secret_index.html")
    with open(os.path.join(secret_dir_path, "index.html"), "w", encoding="utf-8") as out:
        out.write(sec_idx_tpl.render(config=config))

    sec_main_tpl = env.get_template("secret_main.html")
    with open(os.path.join(secret_dir_path, "main.html"), "w", encoding="utf-8") as out:
        out.write(sec_main_tpl.render(config=config, novels=novels))

    print(f"ビルド完了！ブログ記事: {len(posts)}件 / 夢小説: {len(novels)}件")
    print(f"夢小説エリアフォルダ: {secret_dir_name}/")

if __name__ == "__main__":
    build()
