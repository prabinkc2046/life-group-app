"""Published study only. No database or AI calls."""
from html import escape
from modules.reflection_format import read_blocks

import streamlit as st
from modules.reflections import content

STYLE = """
<style>
.rf{--ink:#153f35;--muted:#47675d;color:var(--ink);overflow-wrap:anywhere;
font:400 clamp(16px,1.25vw,18px)/1.65 system-ui}
.rf *{box-sizing:border-box}
.rf-cover{position:relative;isolation:isolate;overflow:hidden;padding:clamp(19px,3vw,32px);
border-radius:18px;background:linear-gradient(118deg,#103e35,#206352);color:white}
.rf-cover:after{content:"";position:absolute;z-index:-1;right:-58px;bottom:-108px;width:250px;height:250px;
border-radius:50%;background:repeating-radial-gradient(circle,transparent 0 12px,#efda9940 13px 14px)}
.rf-tag{font:700 11px/1.5 system-ui;letter-spacing:.14em;text-transform:uppercase;color:#ffdf9f}
.rf-topic{font:650 clamp(23px,3vw,33px)/1.23 system-ui;letter-spacing:-.03em;margin-top:7px;max-width:90%}
.rf-passage{display:flex;align-items:center;gap:9px;font-size:16px;color:#e1f3eb;margin-top:10px;white-space:pre-line}
.rf-passage svg{flex:none;width:19px}
.rf-body{background:white;border:1px solid #dae6df;border-radius:18px;padding:clamp(16px,3vw,30px)}
.rf-heading{font:700 1.12em/1.3 system-ui;letter-spacing:-.02em;margin-bottom:12px;color:#143f34}
.rf-row{display:flex;gap:14px;padding:17px 0;align-items:flex-start}
.rf-row+.rf-row{border-top:1px solid #e5ece8}
.rf-row:last-child{padding-bottom:0}
.rf-num{min-width:30px;padding:0 5px;line-height:30px;border-radius:10px;text-align:center;
font-weight:700;font-size:.84em;background:#e6f2eb;color:#19614c}
.rf-copy{white-space:pre-wrap;min-width:0;flex:1}
.rf-question{font-weight:600}
.rf-answer{margin-top:10px;background:#f0f6f2;border-radius:12px;padding:12px 15px;color:#284e41}
.rf-answer strong{display:block;color:#23624e;font-size:.8em;margin-bottom:3px}
.rf-note{margin-top:16px;background:#fbf6ea;border-left:4px solid #d4ae62;border-radius:4px 16px 16px 4px;
padding:clamp(15px,2vw,24px);color:#4d422f}
.rf-note:first-child{margin:0}
.rf-note .rf-heading{color:#71562b}
.rf-empty{padding:20px;border:1px dashed #bbd3c6;border-radius:14px;color:#426354;background:#f4f9f5}
.rf-big{font-size:clamp(20px,2vw,25px);line-height:1.65}
.rf-small .rf-cover{padding:18px;border-radius:13px}
.rf-small .rf-topic{font-size:22px}
.rf-small .rf-body{border:0;padding:0;background:transparent}
@media(max-width:580px){
.rf-row{gap:9px;padding:13px 0}.rf-num{min-width:24px;line-height:25px;border-radius:8px}
.rf-body{padding:15px 12px}.rf-cover:after{opacity:.45}.rf-topic{max-width:100%}
}

/* Dashboard only. Keep the text size and give wrapped lines the full row. */
.st-key-lgGuide .rf-small .rf-row{padding-block:18px;min-width:0}
.st-key-lgGuide .rf-small .rf-copy{overflow-wrap:anywhere}
.st-key-lgGuide .rf-small .rf-question{white-space:pre-line;line-height:1.65}
.st-key-lgGuide .rf-small .rf-answer{clear:both}
@media(max-width:700px){
  .st-key-lgGuide{padding-inline:10px!important}
  .st-key-lgGuide [data-testid="stExpander"] details{
    padding:0!important;border:0!important;box-shadow:none!important}
  .st-key-lgGuide [data-testid="stExpander"] summary{padding-inline:3px!important}
  .st-key-lgGuide [data-testid="stExpanderDetails"]{padding:8px 2px!important}
  .st-key-lgGuide .rf-small .rf-row{display:flow-root;padding-block:16px}
  .st-key-lgGuide .rf-small .rf-num{float:left;margin:1px 8px 0 0;text-align:center}
  .st-key-lgGuide .rf-small .rf-answer{padding:12px;margin-top:12px}
  .st-key-lgGuide .rf-small .rf-note{padding:14px 12px}
}
.rf-body+.rf-body{margin-top:20px}
.rf-note+.rf-row{margin-top:10px}
</style>"""

def _block(item):
    kind = item.get("kind")
    label = escape(str(item.get("label") or ""))
    text = escape(str(item.get("text") or ""))
    answer = escape(str(item.get("answer") or ""))
    badge = ""
    if kind == "question" and label and len(label) <= 4:
        badge = f'<span class="rf-num">{label}</span>'
        label = ""
    title = f'<div class="rf-heading">{label}</div>' if label else ""
    style = "rf-question" if kind == "question" else "rf-heading" if kind == "heading" else "rf-intro"
    reply = f'<div class="rf-answer"><strong>Answer</strong>{answer}</div>' if answer else ""
    inside = f'<div class="rf-copy">{title}<div class="{style}">{text}</div>{reply}</div>'
    if kind == "note":
        return f'<section class="rf-note">{inside}</section>'
    return f'<div class="rf-row">{badge}{inside}</div>'


def body(questions, reflections, compact, large):
    classes = "rf" + (" rf-small" if compact else "") + (" rf-big" if large else "")
    sections = []
    for title, cell in (("Discussion questions", questions), ("Reflection", reflections)):
        blocks = read_blocks(cell)
        if blocks:
            rows = "".join(_block(item) for item in blocks)
            sections.append(f'<section class="rf-body"><div class="rf-heading">{title}</div>{rows}</section>')
    return f'<div class="{classes}">{"".join(sections)}</div>'


@st.fragment
def _compact(questions, reflections):
    large = st.toggle("Large text", key="rfDashboardSize")
    st.html(body(questions, reflections, True, large))


def show(record, compact=False, *, actions=None):
    topic, passage, questions, reflections = content(record or {})
    if not (questions or reflections):
        st.html('<div class="rf-empty">No study has been published for this meeting yet.</div>')
        if actions:
            actions()
        return
    if topic or passage:
        book = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
                'aria-hidden="true"><path d="M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20"/></svg>')
        title = f'<div class="rf-topic">{escape(topic)}</div>' if topic else ""
        verse = f'<div class="rf-passage">{book}{escape(passage)}</div>' if passage else ""
        st.html(f'<div class="rf {"rf-small" if compact else ""}"><div class="rf-cover">'
                f'<div class="rf-tag">Bible study</div>{title}{verse}</div></div>')
    if compact:
        with st.expander("Read the study", icon=":material/menu_book:"):
            _compact(questions, reflections)
        return
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        large = st.toggle("Large text", key="rfPageSize")
        if actions:
            actions()
    st.html(body(questions, reflections, False, large))