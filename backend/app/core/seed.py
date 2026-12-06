"""Idempotent database seeding helpers for roles, permissions, examinations, and official TNPSC catalog."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.examination import TargetExamination
from app.models.knowledge import KnowledgeSource
from app.models.learning import LearningContentCategory
from app.models.rbac import (
    ROLE_PERMISSION_MAP,
    Permission,
    PermissionKey,
    Role,
    RolePermission,
)
from app.models.syllabus import ExamCategory, ExamPost, Subject

DEFAULT_EXAMINATIONS = [
    ("GROUP_1", "TNPSC Group I", "TNPSC குரூப் I", "Combined Civil Services Examination - I", 1),
    ("GROUP_2", "TNPSC Group II", "TNPSC குரூப் II", "Combined Civil Services Examination - II", 2),
    ("GROUP_2A", "TNPSC Group IIA", "TNPSC குரூப் IIA", "Combined Civil Services Examination - IIA", 3),
    ("GROUP_4", "TNPSC Group IV", "TNPSC குரூப் IV", "Group IV & VAO Ministerial Services", 4),
    (
        "OTHER_TNPSC",
        "Other TNPSC Examinations",
        "பிற TNPSC தேர்வுகள்",
        "Departmental & Technical TNPSC Exams",
        5,
    ),
]

OFFICIAL_EXAM_CATEGORIES = [
    ("GROUP_1", "TNPSC Group I", "TNPSC குரூப் I", "Combined Civil Services Examination - I"),
    ("GROUP_2", "TNPSC Group II", "TNPSC குரூப் II", "Combined Civil Services Examination - II (Interview Posts)"),
    ("GROUP_2A", "TNPSC Group IIA", "TNPSC குரூப் IIA", "Combined Civil Services Examination - II (Non-Interview Posts)"),
    ("GROUP_4", "TNPSC Group IV", "TNPSC குரூப் IV", "Combined Civil Services Examination - IV (Group IV & VAO)"),
    ("CTSE", "Combined Technical Services Examination", "ஒருங்கிணைந்த தொழில்நுட்பப் பணிகள் தேர்வு", "Combined Technical Services Examination"),
    ("GROUP_1B_1C", "TNPSC Group I-B & I-C Services", "TNPSC குரூப் I-B & I-C பணிகள்", "Group I-B and Group I-C Services"),
    ("GROUP_7", "TNPSC Group VII Services", "TNPSC குரூப் VII பணிகள்", "Group VII Services"),
    ("GROUP_8", "TNPSC Group VIII Services", "TNPSC குரூப் VIII பணிகள்", "Group VIII Services"),
    ("DEPARTMENTAL", "TNPSC Departmental Examinations", "TNPSC துறைத் தேர்வுகள்", "Departmental Tests"),
]

OFFICIAL_SOURCES = [
    ("TNPSC Official Portal", "https://www.tnpsc.gov.in/", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Official Syllabus", "https://www.tnpsc.gov.in/english/syllabus.html", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Previous Year Question Papers", "https://tnpsc.gov.in/English/previous-questions.html", "tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Answer Keys", "https://www.tnpsc.gov.in/English/answerkeys.aspx", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TNPSC Tamil Portal", "https://www.tnpsc.gov.in/tamil/Home.aspx", "www.tnpsc.gov.in", "OFFICIAL_TNPSC"),
    ("TN School Education / Samacheer Kalvi", "https://tnschools.gov.in/", "tnschools.gov.in", "OFFICIAL_GOVERNMENT"),
    ("NCERT Textbooks Portal", "https://ncert.nic.in/textbook.php", "ncert.nic.in", "OFFICIAL_GOVERNMENT"),
    ("Press Information Bureau (PIB)", "https://pib.gov.in/", "pib.gov.in", "OFFICIAL_GOVERNMENT"),
    ("Reserve Bank of India (RBI)", "https://www.rbi.org.in/", "www.rbi.org.in", "OFFICIAL_GOVERNMENT"),
    ("ISRO Official Portal", "https://www.isro.gov.in/", "www.isro.gov.in", "OFFICIAL_GOVERNMENT"),
]

SUBJECT_CATALOG = [
    ("GEN_TAMIL", "General Tamil", "பொதுத் தமிழ்"),
    ("GEN_ENGLISH", "General English", "பொது ஆங்கிலம்"),
    ("GEN_STUDIES", "General Studies", "பொது அறிவு"),
    ("IND_HISTORY", "Indian History", "இந்திய வரலாறு"),
    ("TN_HISTORY", "History and Culture of Tamil Nadu", "தமிழக வரலாறு மற்றும் பண்பாடு"),
    ("INM", "Indian National Movement", "இந்திய தேசிய இயக்கம்"),
    ("IND_POLITY", "Indian Polity", "இந்திய ஆட்சியியல்"),
    ("IND_ECONOMY", "Indian Economy", "இந்தியப் பொருளாதாரம்"),
    ("GEOGRAPHY", "Geography", "புவியியல்"),
    ("GEN_SCIENCE", "General Science", "பொது அறிவியல்"),
    ("APTITUDE", "Aptitude and Mental Ability", "திறனறிவு மற்றும் மனக்கணக்கு நுண்ணறிவு"),
    ("TN_DEV_ADMIN", "Development Administration in Tamil Nadu", "தமிழக வளர்ச்சி நிர்வாகம்"),
    ("CURRENT_AFFAIRS", "Current Affairs", "நடப்பு நிகழ்வுகள்"),
]

DEFAULT_LEARNING_CATEGORIES = [
    ("DETAILED_NOTES", "Detailed Study Notes", "விரிவான பாடக் குறிப்புகள்", 1),
    ("SHORT_NOTES", "Short Notes", "சுருக்கக் குறிப்புகள்", 2),
    ("QUICK_REVISION", "Quick Revision Notes", "விரைவுத் திருப்புதல் குறிப்புகள்", 3),
    ("DEFINITIONS", "Important Definitions", "முக்கிய வரையறைகள்", 4),
    ("KEY_FACTS", "Key Facts", "முக்கியத் தகவல்கள்", 5),
    ("IMPORTANT_DATES", "Important Dates", "முக்கியத் தேதிகள்", 6),
    ("HISTORICAL_TIMELINES", "Historical Timelines", "வரலாற்று காலவரிசை", 7),
    ("MATH_FORMULAS", "Mathematical Formulas", "கணித சூத்திரங்கள்", 8),
    ("TABLES_COMPARISONS", "Tables and Comparisons", "அட்டவணைகள் மற்றும் ஒப்பீடுகள்", 9),
    ("DIAGRAMS", "Diagrams", "வரைபடங்கள்", 10),
    ("FAQS", "Frequently Asked Questions", "அடிக்கடி கேட்கப்படும் கேள்விகள்", 11),
    ("PREVIOUS_YEAR_QUESTIONS", "Previous Year Questions", "முந்தைய ஆண்டு வினாக்கள்", 12),
    ("PRACTICE_QUESTIONS", "Practice Questions", "பயிற்சி வினாக்கள்", 13),
    ("FLASHCARDS", "Flashcards", "நினைவூட்டல் அட்டைகள்", 14),
    ("CHAPTER_SUMMARIES", "Chapter Summaries", "பாடச் சுருக்கங்கள்", 15),
    ("REFERENCE_DOCUMENTS", "Reference Documents", "மேற்கோள் ஆவணங்கள்", 16),
    ("DOWNLOADABLE_RESOURCES", "Downloadable Study Resources", "பதிவிறக்கக்கூடிய பாட வளங்கள்", 17),
]


async def ensure_rbac_and_examinations(session: AsyncSession) -> None:
    """Seed RBAC roles, permissions, target examinations, and Phase 3 official catalog if absent."""
    existing_perms = {
        p.permission_key: p
        for p in (await session.execute(select(Permission))).scalars().all()
    }
    for key in PermissionKey:
        if key.value not in existing_perms:
            perm = Permission(permission_key=key.value, description=key.value)
            session.add(perm)
            existing_perms[key.value] = perm
    await session.flush()

    existing_roles = {
        r.name: r for r in (await session.execute(select(Role))).scalars().all()
    }
    for role_enum, (desc, perm_keys) in ROLE_PERMISSION_MAP.items():
        role = existing_roles.get(role_enum.value)
        if role is None:
            role = Role(name=role_enum.value, description=desc)
            session.add(role)
            await session.flush()
            existing_roles[role_enum.value] = role
            for pk in perm_keys:
                session.add(
                    RolePermission(role_id=role.id, permission_id=existing_perms[pk.value].id)
                )

    existing_exams = {
        e.code for e in (await session.execute(select(TargetExamination))).scalars().all()
    }
    for code, name_en, name_ta, desc_en, order in DEFAULT_EXAMINATIONS:
        if code not in existing_exams:
            session.add(
                TargetExamination(
                    code=code,
                    name_en=name_en,
                    name_ta=name_ta,
                    description_en=desc_en,
                    is_active=True,
                    display_order=order,
                )
            )

    existing_cats = {
        c.code: c for c in (await session.execute(select(ExamCategory))).scalars().all()
    }
    for code, name_en, name_ta, cls_name in OFFICIAL_EXAM_CATEGORIES:
        if code not in existing_cats:
            cat = ExamCategory(
                code=code,
                name_en=name_en,
                name_ta=name_ta,
                classification=cls_name,
                official_source_url="https://www.tnpsc.gov.in/",
                status="PUBLISHED",
            )
            session.add(cat)
            await session.flush()
            existing_cats[code] = cat
            if code == "GROUP_4":
                session.add(
                    ExamPost(
                        exam_category_id=cat.id,
                        post_name_en="Village Administrative Officer (VAO)",
                        post_name_ta="கிராம நிர்வாக அலுவலர் (VAO)",
                        description="Official post under Combined Civil Services Examination - IV.",
                    )
                )

    existing_sources = {
        s.source_url for s in (await session.execute(select(KnowledgeSource))).scalars().all()
    }
    for sname, surl, dom, auth in OFFICIAL_SOURCES:
        if surl not in existing_sources:
            session.add(
                KnowledgeSource(
                    source_name=sname,
                    source_url=surl,
                    allowed_domain=dom,
                    source_authority=auth,
                    synchronization_enabled=True,
                    status="ACTIVE",
                )
            )

    existing_subjects = {
        s.subject_code for s in (await session.execute(select(Subject))).scalars().all()
    }
    for scode, sen, sta in SUBJECT_CATALOG:
        if scode not in existing_subjects:
            session.add(Subject(subject_code=scode, name_en=sen, name_ta=sta))

    existing_cats = {
        c.code for c in (await session.execute(select(LearningContentCategory))).scalars().all()
    }
    for ccode, cen, cta, order in DEFAULT_LEARNING_CATEGORIES:
        if ccode not in existing_cats:
            session.add(
                LearningContentCategory(
                    code=ccode,
                    name_en=cen,
                    name_ta=cta,
                    is_system_default=True,
                    is_active=True,
                    display_order=order,
                )
            )

    await session.flush()
