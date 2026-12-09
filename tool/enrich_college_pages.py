"""Add college-specific depth to the university attendance calculator pages.

Each page gets:
  * a "how many classes can you miss" table computed from that college's own thresholds
  * a worked example built around that college's rule structure
  * college-specific FAQs (visible + FAQPage JSON-LD), replacing the generic formula FAQs
  * a shorter, link-out version of the shared formula section

Idempotent: re-running replaces the generated block between markers.
Run: python3 tool/enrich_college_pages.py
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START, END = "<!-- college-depth:start -->", "<!-- college-depth:end -->"


def misses(n, pct):
    """Most absences allowed out of n classes while staying at or above pct%."""
    return math.floor(n * (100 - pct) / 100 + 1e-9)


def table(head, rows):
    th = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" if i else f"<th>{c}</th>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<table class="bands"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def skip_table(levels, sizes=(30, 45, 60)):
    head = ["Classes in the course"] + [label for label, _ in levels]
    rows = [[f"{n} classes"] + [str(misses(n, p)) for _, p in levels] for n in sizes]
    return table(head, rows)


COLLEGES = {
    "lpu": {
        "name": "LPU",
        "intro": "LPU’s floor is 75% per course, and condonation can stretch that by up to 10 points, so the real hard line sits at 65%. Here is what those two numbers mean in absences.",
        "skip": skip_table([("Absences at 75%", 75), ("Absences at 65% (only with condonation)", 65)]),
        "extra": (
            "<h2>How LPU condonation depends on your past terms</h2>"
            "<p>LPU’s published examination policy doesn’t give everyone the full 10%. The share of a shortage that can be condoned is tied to your aggregate attendance in previous terms:</p>"
            + table(["Your aggregate in previous term(s)", "Shortage that may be condoned"],
                    [["90% or more", "up to 10%"], ["85% to below 90%", "up to 8%"], ["80% to below 85%", "up to 6%"], ["75% to below 80%", "up to 4%"]])
            + "<p>Benefits from more than one previous term can add up, but the total is capped at 10% in a term. First-term students have no history yet, so check your programme’s rule for them.</p>"
            '<p class="calc-sub">Source: LPU examination policy as circulated to students (an older edition; your batch’s UMS version is final).</p>'
        ),
        "example": "You’re at 67% in a course this term after an illness. Your last two terms were both in the 80–85% band, worth 6% each. Together that’s 12%, capped at 10%, which lifts you to 77%, above 75%. If your previous terms were in the 75–80% band instead, you’d get 4% + 4% = 8%, reaching only 75%, with no margin at all.",
        "faqs": [
            ("Does LPU condonation depend on my previous semesters?", "Yes. LPU’s exam policy links how much shortage can be condoned to your aggregate attendance in previous terms: from up to 4% (75–80% before) to up to 10% (90% or more before), capped at 10% a term."),
            ("What happens below 65% at LPU?", "Even the maximum 10% condonation can’t bring you back to 75%, so you risk being detained from that course’s end-term exam."),
            ("Is LPU’s attendance rule per subject or overall?", "The 75% applies to each course. Track each one separately so one weak subject doesn’t catch you out."),
        ],
    },
    "vit": {
        "name": "VIT",
        "intro": "VIT checks 75% again before every evaluation, CAT-I, CAT-II and the FAT, so your absence budget grows through the semester but is tested three times.",
        "skip": table(["Checkpoint (example course)", "Classes held so far", "Most absences allowed at 75%"],
                      [["Before CAT-I", "20", str(misses(20, 75))], ["Before CAT-II", "40", str(misses(40, 75))], ["Before the FAT", "60", str(misses(60, 75))]])
            + '<p class="calc-sub">Class counts are an illustration; use your course’s real numbers from VTOP in the calculator.</p>',
        "extra": (
            "<h2>Why the early checkpoint is the dangerous one</h2>"
            "<p>Because the 25% allowance is counted on classes held so far, it is smallest at the start. Five absences in the first four weeks can debar you from CAT-I even though the same five absences would be harmless by the FAT. Spread absences out, and keep the first month clean.</p>"
        ),
        "example": "A course has held 20 classes before CAT-I and you’ve attended 14 (70%). Attending the next 4 in a row takes you to 18 of 24, which is exactly 75%. Miss one of them and you’re debarred from CAT-I. By the FAT, with 60 classes held, the same course would allow 15 absences.",
        "faqs": [
            ("Does VIT give separate medical leave?", "No. Under the FFCS regulations the 25% allowance covers every kind of absence, including medical, personal and event leave, so there is no extra pool."),
            ("When does VIT check attendance?", "Before each CAT and before the FAT. Falling below 75% at any checkpoint debars you from that component; being debarred from the FAT means an N grade and re-registering the course."),
            ("Who is exempt from VIT’s 75% rule?", "Students with a CGPA of 9.00 or above and no backlogs, re-checked before each CAT and FAT. The exemption does not apply in summer semesters."),
        ],
    },
    "srm": {
        "name": "SRM",
        "intro": "SRM applies 75% to every subject, theory and lab alike. Labs have far fewer sessions, so each absence costs much more.",
        "skip": table(["Course type (example)", "Sessions in the semester", "Most absences allowed at 75%"],
                      [["Theory course", "60 hours", str(misses(60, 75))], ["Theory course", "45 hours", str(misses(45, 75))], ["Lab course", "15 sessions", str(misses(15, 75))], ["Lab course", "12 sessions", str(misses(12, 75))]])
            + '<p class="calc-sub">Session counts vary by course; check the SRM portal for yours.</p>',
        "extra": (
            "<h2>Two conditions, not one</h2>"
            "<p>SRM’s exam FAQ lists 75% attendance and a 50% internal score in each subject as separate conditions for the end-semester exam. Clearing attendance alone isn’t enough, and strong internals don’t make up for a shortage.</p>"
        ),
        "example": "In a 12-session lab, missing 3 sessions leaves you at exactly 75%; a fourth drops you to 66.7% and out of that lab’s exam. In a 60-hour theory course, the same three absences would leave you at 95%.",
        "faqs": [
            ("Do labs count separately at SRM?", "Yes. The 75% rule applies to each subject, theory and non-theory, so a lab is judged on its own sessions."),
            ("Is attendance the only condition for SRM end-semester exams?", "No. SRM’s exam FAQ also lists a 50% internal score in each subject alongside the 75% attendance requirement."),
            ("What happens if I fall below 75% at SRM?", "You can’t write that subject’s end-semester exam. The regulations route students to a compensatory course or re-registration to clear the shortage."),
        ],
    },
    "kl-university": {
        "name": "KL University",
        "intro": "KL’s target is 85%, with 75% as the hard floor. Between the two you can be condoned, but you lose your attendance marks.",
        "skip": skip_table([("Absences at 85%", 85), ("Absences at 75% (condonation range floor)", 75)]),
        "extra": (
            "<h2>Every absence can cost you marks at KL</h2>"
            "<p>KLEF awards up to 5 marks for attendance in each course (all programmes except law). Even a condoned shortage below 85% earns zero:</p>"
            + table(["Attendance", "Marks", "Absences allowed in a 60-class course"],
                    [["98–100%", "5", str(misses(60, 98))], ["95–97%", "4", str(misses(60, 95))], ["92–94%", "3", str(misses(60, 92))], ["89–91%", "2", str(misses(60, 89))], ["85–88%", "1", str(misses(60, 85))], ["Below 85%", "0 (even if condoned)", "–"]])
            + '<p class="calc-sub">Source: <a href="https://www.kluniversity.in/site/attendance.htm" rel="noopener">KLEF attendance requirement</a>. Law programmes use a separate scale starting at 70%.</p>'
        ),
        "example": "In a 60-class course, 1 absence keeps all 5 attendance marks. At 4 absences you’re down to 3 marks, and at 9 absences (85%) you hold on to just 1. The 10th absence takes you below 85%: you now need condonation with documents, and the attendance marks are gone.",
        "faqs": [
            ("Do I lose attendance marks if my shortage is condoned at KL?", "Yes. KLEF gives zero attendance marks below 85%, even when the shortage is condoned."),
            ("What is the attendance rule for law students at KL?", "BBA-LLB, LLB and LLM have their own scale: the lower limit for condonation is 65%, and attendance marks start at 70%."),
            ("Is condonation automatic between 75% and 85% at KL?", "No. It is for medical or unavoidable reasons and needs supporting documents such as medical certificates and case files."),
        ],
    },
    "jain-university": {
        "name": "Jain University",
        "intro": "Jain asks for 85% in each subject. Condonation of up to 10% is possible, but only at the Dean’s or Director’s discretion and only if you have at least 75% for the semester.",
        "skip": skip_table([("Absences at 85%", 85), ("Absences at 75% (condonation floor)", 75)]),
        "extra": (
            "<h2>Why 85% leaves so little room</h2>"
            "<p>At 85% you can miss roughly 3 classes in every 20. A single week of illness in a subject that meets daily can use up most of a month’s allowance. Students used to the common 75% rule run out of room about twice as fast.</p>"
        ),
        "example": "A subject has held 40 classes and you’ve attended 33 (82.5%). You’re below 85%, so you need to attend the next 7 in a row to get back to 40 of 47 (85.1%). If you can’t, condonation is possible only because you’re above 75%, and it remains the Dean’s decision.",
        "faqs": [
            ("Is condonation automatic at Jain University?", "No. The Dean or Director may consider condonation of up to 10%, at their discretion."),
            ("Can I get condonation at Jain with 72% attendance?", "No. Condonation is only considered if you have at least 75% attendance in that semester."),
            ("Is Jain University’s 85% rule per subject?", "The policy asks for 85% of the classes conducted in each subject, so track every subject separately."),
        ],
    },
    "sastra": {
        "name": "SASTRA",
        "intro": "SASTRA doesn’t have one cut-off; it has bands, each with a higher cost. Here is how many absences put you in each band.",
        "skip": skip_table([("Stay at 75%+", 75), ("70% band", 70), ("65% band", 65), ("60% band", 60)])
            + '<p class="calc-sub">Each column shows the most absences that keep you at or above that percentage.</p>',
        "extra": (
            "<h2>What each band costs you</h2>"
            "<p>Below 75% you can still write the exam, but every band adds a cost: a condonation fee per course from 70%, a caution deposit from 65%, and compulsory special classes from 60%. Below 60% in a course you complete an approved MOOC equivalent or repeat, and a cumulative average below 50% across all courses means repeating the semester. Fee amounts are set by the university and announced in circulars.</p>"
        ),
        "example": "In a 45-class course, 11 absences keeps you at 75.6%, with no fee. The 12th absence drops you to 73.3%, into the condonation-fee band. At 16 absences you’re at 64.4%, which means fee, caution deposit and special classes before you can write.",
        "faqs": [
            ("How much is the SASTRA condonation fee?", "The fee is prescribed by the university and announced in circulars, so check the current one. It is charged per course, which adds up quickly if several courses fall short."),
            ("Does SASTRA’s 50% rule apply per course?", "No. The 50% rule is about cumulative attendance across all your courses; below it you redo the semester even if individual courses are condoned."),
            ("Can I still write SASTRA exams below 75%?", "Yes, down to 60% in a course, with a fee, then a caution deposit, then special classes as you drop through each band."),
        ],
    },
}


def build_block(c):
    faq_html = "".join(f'<details class="faq"{" open" if i == 0 else ""}><summary>{q}</summary><p>{a}</p></details>' for i, (q, a) in enumerate(c["faqs"]))
    return (
        f"{START}\n"
        f'      <h2>How many classes can you miss at {c["name"]}?</h2>\n'
        f'      <p>{c["intro"]}</p>\n'
        f'      {c["skip"]}\n'
        f'      {c["extra"]}\n'
        f"      <h2>Worked example</h2>\n"
        f'      <p>{c["example"]}</p>\n'
        f"      <h2>How the calculation works</h2>\n"
        f'      <p>Percentage is attended ÷ held × 100. The calculator above works out the classes you can miss or need to attend for any target. <a href="attendance-calculator">See the formulas step by step</a>.</p>\n'
        f'      <h2>{c["name"]} attendance FAQs</h2>\n'
        f"      {faq_html}\n"
        f"      {END}"
    )


def faq_jsonld(c):
    return json.dumps({
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in c["faqs"]],
    }, ensure_ascii=False)


def process(slug, c):
    path = ROOT / f"{slug}-attendance-calculator.html"
    s = path.read_text(encoding="utf-8")
    block = build_block(c)
    if START in s:
        s = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, s, flags=re.S)
    else:
        # Replace the generic formula section and generic FAQs with the college block.
        pat = re.compile(r"\s*<h2>How the calculation works</h2>.*?(?=\s*<h2>Other college calculators</h2>)", re.S)
        assert pat.search(s), f"{slug}: anchor not found"
        s = pat.sub(lambda _: "\n\n      " + block + "\n", s, count=1)
    s = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "FAQPage".*?</script>',
               lambda _: f'<script type="application/ld+json">{faq_jsonld(c)}</script>', s, count=1, flags=re.S)
    path.write_text(s, encoding="utf-8")
    return path.name


if __name__ == "__main__":
    for slug, c in COLLEGES.items():
        print("updated", process(slug, c))
