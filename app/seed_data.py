"""Deterministic demo dataset for Nexus CCRM.

Run directly to (re)build a populated showcase database::

    python -m app.seed_data --reset
"""

from __future__ import annotations

import argparse
import random
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import SessionLocal, engine, utcnow
from .models import (
    AuditLog,
    Base,
    College,
    Company,
    Contact,
    Engagement,
    Enquiry,
    Event,
    FollowUp,
    MoU,
    Registration,
    User,
)
from .security import hash_password

RNG = random.Random(2026)
TODAY = date.today()
NOW = utcnow().replace(hour=10, minute=0, second=0, microsecond=0)


def _dt(days: int, hour: int = 10) -> datetime:
    """Build a local wall-clock time and store it as naive UTC (display shifts back)."""
    local = datetime.combine(TODAY + timedelta(days=days), time(hour=hour))
    return local.astimezone().astimezone(timezone.utc).replace(tzinfo=None)


def _d(days: int) -> date:
    return TODAY + timedelta(days=days)


COLLEGES = [
    ("COEP Technological University", "COEP", "Pune", "Maharashtra", "AUTONOMOUS", "NAAC A+", 6200,
     "Dr. Meera Joshi", "meera.joshi@coep.ac.in", "+91 98220 11223"),
    ("Vellore Institute of Technology", "VIT", "Vellore", "Tamil Nadu", "DEEMED", "NAAC A++", 22000,
     "Prof. Ramesh Kumar", "ramesh.kumar@vit.ac.in", "+91 98401 33445"),
    ("National Institute of Technology Trichy", "NITT", "Tiruchirappalli", "Tamil Nadu", "GOVERNMENT", "NAAC A+", 7800,
     "Dr. S. Lakshmi", "lakshmi@nitt.edu", "+91 94430 55667"),
    ("Delhi Technological University", "DTU", "New Delhi", "Delhi", "GOVERNMENT", "NAAC A+", 15000,
     "Prof. Anil Verma", "anil.verma@dtu.ac.in", "+91 98110 77889"),
    ("BITS Pilani", "BITS", "Pilani", "Rajasthan", "DEEMED", "NAAC A", 17000,
     "Dr. Nandita Rao", "nandita.rao@bits-pilani.ac.in", "+91 99280 99001"),
    ("IIIT Hyderabad", "IIITH", "Hyderabad", "Telangana", "DEEMED", "NAAC A", 5000,
     "Prof. Krishnan Iyer", "krishnan.iyer@iiit.ac.in", "+91 90000 22334"),
    ("College of Engineering Trivandrum", "CET", "Thiruvananthapuram", "Kerala", "GOVERNMENT", "NAAC A", 4100,
     "Dr. Anitha Nair", "anitha.nair@cet.ac.in", "+91 98950 44556"),
    ("PES University", "PES", "Bengaluru", "Karnataka", "PRIVATE", "NAAC A+", 18000,
     "Mr. Sandeep Gowda", "sandeep.gowda@pes.edu", "+91 99000 66778"),
    ("Jadavpur University", "JU", "Kolkata", "West Bengal", "GOVERNMENT", "NAAC A+", 12000,
     "Dr. Subir Banerjee", "subir.banerjee@jadavpuruniversity.in", "+91 98300 88990"),
    ("Anna University", "AU", "Chennai", "Tamil Nadu", "GOVERNMENT", "NAAC A++", 20000,
     "Prof. K. Saravanan", "saravanan@annauniv.edu", "+91 94440 11224"),
    ("Manipal Institute of Technology", "MIT", "Manipal", "Karnataka", "DEEMED", "NAAC A+", 14000,
     "Dr. Rekha Shetty", "rekha.shetty@manipal.edu", "+91 98450 33446"),
    ("Sardar Patel Institute of Technology", "SPIT", "Mumbai", "Maharashtra", "AUTONOMOUS", "NAAC A", 3600,
     "Prof. Vivek Deshmukh", "vivek.deshmukh@spit.ac.in", "+91 98200 55668"),
]

COMPANIES = [
    ("Infosys", "IT Services", "Bengaluru", "Strategic", "STRATEGIC", "ACTIVE", 50000),
    ("Tata Consultancy Services", "IT Services", "Mumbai", "Enterprise", "STRATEGIC", "ACTIVE", 60000),
    ("Zoho Corporation", "Product Engineering", "Chennai", "Enterprise", "STRATEGIC", "ACTIVE", 12000),
    ("Freshworks", "SaaS", "Chennai", "Enterprise", "PREFERRED", "ACTIVE", 5000),
    ("Persistent Systems", "IT Services", "Pune", "Enterprise", "PREFERRED", "ACTIVE", 22000),
    ("Thoughtworks", "Consulting", "Bengaluru", "Enterprise", "PREFERRED", "ACTIVE", 11000),
    ("Bosch Global Software", "Engineering R&D", "Bengaluru", "Enterprise", "ACTIVE", "ACTIVE", 25000),
    ("Qualcomm India", "Semiconductors", "Hyderabad", "Enterprise", "STRATEGIC", "ACTIVE", 18000),
    ("Razorpay", "Fintech", "Bengaluru", "Mid-market", "PREFERRED", "ACTIVE", 3500),
    ("Zerodha", "Fintech", "Bengaluru", "Mid-market", "ACTIVE", "ACTIVE", 1200),
    ("Siemens Technology", "Industrial Tech", "Pune", "Enterprise", "ACTIVE", "ACTIVE", 20000),
    ("Deloitte India", "Consulting", "Gurugram", "Enterprise", "ACTIVE", "PAUSED", 45000),
    ("L&T Technology Services", "Engineering R&D", "Vadodara", "Enterprise", "ACTIVE", "ACTIVE", 24000),
    ("Google India", "Product Engineering", "Bengaluru", "Enterprise", "PROSPECT", "ACTIVE", 9000),
]

CONTACT_NAMES = [
    ("Rohan Mehta", "Campus Hiring Lead"), ("Sneha Kulkarni", "University Relations Manager"),
    ("Aditya Nair", "Talent Acquisition Head"), ("Ishita Bansal", "HR Business Partner"),
    ("Karthik Raman", "Engineering Manager"), ("Divya Pillai", "Early Careers Lead"),
    ("Nikhil Sethi", "Director — Academia"), ("Ananya Ghosh", "Program Manager"),
    ("Vikram Rao", "Head of Talent"), ("Pooja Desai", "Campus Program Manager"),
    ("Siddharth Jain", "VP Engineering"), ("Tanvi Shah", "Employer Branding Lead"),
    ("Harish Kumar", "Senior Recruiter"), ("Megha Suresh", "CSR & University Lead"),
    ("Rahul Bose", "Principal Architect"), ("Neha Kapoor", "People Operations"),
    ("Arvind Menon", "Head — Innovation Labs"), ("Shruti Patil", "Talent Partner"),
    ("Kunal Verma", "Campus Recruiter"), ("Lakshmi Narayan", "Director — Partnerships"),
]

STUDENTS = [
    "Aarav Sharma", "Diya Patel", "Vihaan Reddy", "Ananya Singh", "Arjun Nair", "Isha Gupta",
    "Kabir Joshi", "Meera Iyer", "Rohan Das", "Sara Khan", "Aditya Rao", "Nisha Verma",
    "Karan Malhotra", "Priyanka Bose", "Siddharth Menon", "Aisha Sheikh", "Dev Mishra", "Riya Kapoor",
    "Yash Agarwal", "Tara Krishnan", "Manav Shah", "Sneha Pillai", "Ved Kulkarni", "Zoya Ali",
]


def _slug(name: str) -> str:
    return "".join(ch for ch in name.lower() if ch.isalnum())


def _college_code(state: str) -> str:
    return state


def seed(db: Session) -> None:
    admin = User(
        name="Ananya Rao", email="admin@nexusccrm.in", title="Head of Corporate Relations",
        role="ADMIN", password_hash=hash_password("Admin@123"),
    )
    manager = User(
        name="Priya Menon", email="priya@nexusccrm.in", title="Senior Relationship Manager",
        role="MANAGER", password_hash=hash_password("Manager@123"),
    )
    officer = User(
        name="Arjun Iyer", email="arjun@nexusccrm.in", title="Campus Engagement Officer",
        role="OFFICER", password_hash=hash_password("Officer@123"),
    )
    viewer = User(
        name="Kabir Shah", email="viewer@nexusccrm.in", title="Placement Analyst",
        role="VIEWER", password_hash=hash_password("Viewer@123"),
    )
    db.add_all([admin, manager, officer, viewer])
    db.flush()
    owners = [admin, manager, officer]

    colleges: dict[str, College] = {}
    for index, (name, code, city, state, ctype, accreditation, students, po, email, phone) in enumerate(COLLEGES):
        college = College(
            name=name, code=code, city=city, state=state, type=ctype,
            accreditation=accreditation, student_count=students, placement_officer=po,
            po_email=email, po_phone=phone, website=f"https://www.{code.lower()}.ac.in",
            notes=f"Tier-1 talent pool in {city}. Strong {RNG.choice(['CSE', 'ECE', 'IT', 'Data Science'])} cohort.",
            created_at=_dt([-700, -620, -540, -460, -380, -320, -270, -220, -170, -120, -70, -20][index], 9),
        )
        db.add(college)
        colleges[code] = college
    db.flush()

    companies: dict[str, Company] = {}
    used_contacts: set[tuple[str, str]] = set()
    for index, (name, industry, city, size, tier, cstatus, headcount) in enumerate(COMPANIES):
        company = Company(
            name=name, industry=industry, hq_city=city, size_band=f"{headcount:,} employees",
            tier=tier, status=cstatus, owner_id=owners[index % len(owners)].id,
            website=f"https://www.{_slug(name)}.com",
            notes=f"{industry} partner. Preferred hiring focus on {RNG.choice(['data', 'platform', 'product', 'cloud'])} roles.",
            created_at=_dt([-700, -640, -580, -520, -460, -330, -290, -250, -210, -170, -130, -90, -50, -15][index], 10),
        )
        db.add(company)
        db.flush()
        companies[name] = company
        for slot in range(2):
            contact_name, designation = CONTACT_NAMES[(index * 2 + slot) % len(CONTACT_NAMES)]
            if (name, contact_name) in used_contacts:
                continue
            used_contacts.add((name, contact_name))
            first, last = contact_name.split()
            email = f"{first.lower()}.{last.lower()}@{_slug(name)}.com"
            db.add(
                Contact(
                    company_id=company.id, name=contact_name, designation=designation,
                    email=email, phone=f"+91 9{RNG.randint(100000000, 899999999)}",
                    linkedin=f"https://linkedin.com/in/{first.lower()}-{last.lower()}",
                    is_primary=(slot == 0),
                )
            )
    db.flush()

    mou_specs = [
        ("COEP", "Infosys", "Campus Hiring & Internship Partnership", -420, 210, "ACTIVE", "Placements, internships and faculty exchange across engineering programs."),
        ("VIT", "Zoho Corporation", "Applied Engineering CoE", -300, 10, "ACTIVE", "CoE in applied engineering, hackathons and annual campus hiring."),
        ("NITT", "Qualcomm India", "Semiconductor Talent Pipeline", -180, 25, "ACTIVE", "VLSI internships, capstone mentorship and research collaboration."),
        ("DTU", "Tata Consultancy Services", "Digital Talent Alliance", -600, 365, "ACTIVE", "Large-scale campus hiring, digital certifications and guest lectures."),
        ("BITS", "Freshworks", "Product Engineering Internship MoU", -120, 38, "ACTIVE", "Paid internships, product bootcamps and mentorship circles."),
        ("IIITH", "Google India", "Research & Early Talent MoU", -90, 640, "DRAFT", "Joint research, PhD internships and applied data workshops."),
        ("CET", "Persistent Systems", "Regional Hiring Partnership", -365, -40, "EXPIRED", "Regional campus hiring and internship conversion program."),
        ("PES", "Thoughtworks", "Agile Academy Collaboration", -240, 480, "ACTIVE", "Agile curriculum co-design, hackathons and placement drives."),
        ("JU", "Bosch Global Software", "Embedded Systems Collaboration", -500, -60, "EXPIRED", "Embedded systems lab, internships and joint publications."),
        ("AU", "Razorpay", "Fintech Talent Partnership", -150, 260, "ACTIVE", "Fintech internships, payments workshops and hiring pipeline."),
        ("MIT", "Siemens Technology", "Industry 4.0 Learning Partnership", -200, 520, "ACTIVE", "Industry 4.0 certifications, plant visits and internships."),
        ("SPIT", "L&T Technology Services", "Engineering Services Pipeline", -80, 700, "ACTIVE", "Design thinking workshops, internships and campus placements."),
        ("COEP", "Zerodha", "Fintech Product Studio", -30, 330, "DRAFT", "Product studio, trading systems workshop and internship slots."),
        ("VIT", "Deloitte India", "Consulting Academy", -420, -90, "TERMINATED", "Consulting academy pilot. Paused after restructuring."),
        ("AU", "Infosys", "Springboard Campus Program", -700, 90, "ACTIVE", "Springboard certifications and fresher hiring."),
    ]
    for code, company_name, title, start_off, end_off, mou_status, scope in mou_specs:
        signed = _d(start_off)
        db.add(
            MoU(
                college_id=colleges[code].id,
                company_id=companies[company_name].id,
                title=title,
                signed_on=signed,
                valid_from=signed,
                valid_until=_d(end_off),
                status=mou_status,
                scope=scope,
                document_url=f"https://docs.nexusccrm.in/mou/{code.lower()}-{_slug(company_name)}.pdf",
                created_by_id=admin.id,
            )
        )

    event_specs = [
        ("Autumn Campus Drive 2026", "CAMPUS_DRIVE", "PES", "Infosys", -35, "COMPLETED", "OFFLINE", "PES Auditorium", 220),
        ("Cloud Native Engineering Workshop", "WORKSHOP", "COEP", "Thoughtworks", -22, "COMPLETED", "OFFLINE", "COEP Seminar Hall", 120),
        ("Fintech Product Sprint", "HACKATHON", "AU", "Razorpay", -12, "COMPLETED", "HYBRID", "Anna University Innovation Hub", 150),
        ("Embedded Systems Bootcamp", "WORKSHOP", "MIT", "Bosch Global Software", -8, "COMPLETED", "OFFLINE", "MIT Lab Complex", 80),
        ("VLSI Career Pathways", "WEBINAR", "NITT", "Qualcomm India", -3, "COMPLETED", "ONLINE", "Virtual", 300),
        ("SaaS Product Teardown", "WORKSHOP", "VIT", "Freshworks", 4, "PLANNED", "ONLINE", "Virtual", 200),
        ("Winter Placement Drive", "CAMPUS_DRIVE", "DTU", "Tata Consultancy Services", 9, "PLANNED", "OFFLINE", "DTU Convention Centre", 400),
        ("Data Systems Research Colloquium", "SEMINAR", "IIITH", "Google India", 16, "PLANNED", "HYBRID", "IIIT Hyderabad Auditorium", 180),
        ("Agile Foundations Masterclass", "WORKSHOP", "PES", "Thoughtworks", 24, "PLANNED", "OFFLINE", "PES Campus", 100),
        ("Design Thinking Sprint", "WORKSHOP", "SPIT", "L&T Technology Services", 32, "PLANNED", "OFFLINE", "SPIT Innovation Lab", 90),
        ("Industry 4.0 Awareness Session", "SEMINAR", "MIT", "Siemens Technology", 45, "PLANNED", "ONLINE", "Virtual", 250),
        ("Spring Hackathon", "HACKATHON", "COEP", "Zoho Corporation", 58, "PLANNED", "OFFLINE", "COEP Incubation Centre", 160),
        ("Campus Connect Meetup", "MEETUP", "BITS", "Freshworks", -420, "COMPLETED", "OFFLINE", "BITS Pilani Auditorium", 140),
        ("Consulting Case Workshop", "WORKSHOP", "JU", "Deloitte India", -470, "CANCELLED", "ONLINE", "Virtual", 120),
        ("Fresher Hiring Kickoff", "CAMPUS_DRIVE", "CET", "Persistent Systems", -95, "COMPLETED", "OFFLINE", "CET Main Hall", 180),
    ]
    events: list[Event] = []
    for title, etype, code, company_name, day_off, estatus, mode, venue, capacity in event_specs:
        event = Event(
            title=title, type=etype, college_id=colleges[code].id, company_id=companies[company_name].id,
            starts_at=_dt(day_off, 10), ends_at=_dt(day_off, 16), mode=mode, venue=venue,
            capacity=capacity, status=estatus, created_by_id=officer.id,
            description=f"{title} delivered with {company_name} for the {code} campus network.",
        )
        db.add(event)
        events.append(event)
    db.flush()

    for event in events:
        if event.status != "COMPLETED":
            continue
        seats = min(event.capacity, RNG.randint(12, 30))
        for index in range(seats):
            student = STUDENTS[(event.id * 7 + index) % len(STUDENTS)]
            suffix = f"{event.id}{index}"
            db.add(
                Registration(
                    event_id=event.id,
                    student_name=student,
                    student_email=f"{student.split()[0].lower()}.{suffix}@students.edu.in",
                    college_id=event.college_id,
                    status="ATTENDED" if index < seats - 2 else "REGISTERED",
                )
            )
    for event in [e for e in events if e.status == "PLANNED"][:4]:
        for index in range(RNG.randint(7, 18)):
            student = STUDENTS[(event.id * 5 + index) % len(STUDENTS)]
            db.add(
                Registration(
                    event_id=event.id,
                    student_name=student,
                    student_email=f"{student.split()[0].lower()}.{event.id}{index}@students.edu.in",
                    college_id=event.college_id,
                    status="REGISTERED",
                )
            )

    engagement_specs = [
        ("COEP", "Infosys", "PLACEMENT", "Infosys Campus Placement — 32 offers", 32, "COMPLETED", -430, -410, 6.5),
        ("VIT", "Zoho Corporation", "INTERNSHIP", "Zoho Summer Internship — Batch of 24", 24, "COMPLETED", -260, -190, 4.0),
        ("NITT", "Qualcomm India", "INTERNSHIP", "VLSI Internship Program", 12, "ACTIVE", -60, 30, 5.5),
        ("DTU", "Tata Consultancy Services", "PLACEMENT", "TCS National Qualifier Drive", 48, "COMPLETED", -420, -410, 7.0),
        ("BITS", "Freshworks", "INTERNSHIP", "Product Engineering Internship", 18, "ACTIVE", -45, 45, 4.5),
        ("IIITH", "Google India", "RESEARCH", "Applied Data Research Residency", 6, "PROPOSED", 20, 200, None),
        ("PES", "Thoughtworks", "TRAINING", "Agile Practitioner Bootcamp", 60, "COMPLETED", -200, -180, None),
        ("AU", "Razorpay", "INTERNSHIP", "Payments Platform Internship", 20, "ACTIVE", -5, 60, 3.8),
        ("MIT", "Siemens Technology", "PROJECT", "Industry 4.0 Capstone Projects", 15, "ACTIVE", -90, 20, None),
        ("SPIT", "L&T Technology Services", "PLACEMENT", "LTTS Campus Placement Drive", 22, "COMPLETED", -240, -230, 5.2),
        ("COEP", "Zoho Corporation", "GUEST_LECTURE", "Guest Lecture: Building at Scale", 240, "COMPLETED", -40, -40, None),
        ("VIT", "Infosys", "TRAINING", "Springboard Certification Cohort", 110, "ACTIVE", -190, 40, None),
        ("CET", "Persistent Systems", "PLACEMENT", "Persistent Regional Hiring", 26, "COMPLETED", -500, -490, 4.8),
        ("JU", "Deloitte India", "GUEST_LECTURE", "Consulting Careers Masterclass", 180, "DROPPED", -120, -120, None),
        ("DTU", "Qualcomm India", "INTERNSHIP", "Hardware Design Internship", 10, "COMPLETED", -380, -330, 5.0),
        ("NITT", "Bosch Global Software", "PROJECT", "Autonomous Systems Capstone", 14, "ACTIVE", -50, 50, None),
        ("PES", "Razorpay", "PLACEMENT", "Razorpay Fintech Hiring Day", 16, "COMPLETED", -210, -205, 9.0),
        ("COEP", "Thoughtworks", "INTERNSHIP", "Consulting Internship Program", 9, "PROPOSED", 25, 120, 4.0),
        ("MIT", "Zoho Corporation", "PLACEMENT", "Zoho Off-campus Drive", 19, "ACTIVE", -15, 15, 4.2),
        ("SPIT", "Freshworks", "INTERNSHIP", "SaaS Engineering Internship", 11, "PROPOSED", 30, 150, 3.5),
        ("VIT", "Qualcomm India", "RESEARCH", "Wireless Systems Research Sprint", 5, "ACTIVE", -8, 90, None),
        ("AU", "Infosys", "PLACEMENT", "Infosys Springboard Hiring", 28, "COMPLETED", -150, -140, 6.0),
        ("IIITH", "Razorpay", "INTERNSHIP", "Fintech Data Internship", 8, "ACTIVE", -3, 55, 4.8),
        ("CET", "Bosch Global Software", "TRAINING", "Embedded Systems Upskilling", 45, "COMPLETED", -540, -510, None),
    ]
    for code, company_name, etype, title, count, estatus, start_off, end_off, stipend in engagement_specs:
        db.add(
            Engagement(
                college_id=colleges[code].id, company_id=companies[company_name].id, type=etype,
                title=title, students_count=count, status=estatus, start_date=_d(start_off),
                end_date=_d(end_off), stipend_lpa=stipend, owner_id=owners[count % len(owners)].id,
                notes=f"{etype.replace('_', ' ').title()} engagement with {company_name}.",
            )
        )

    enquiry_specs = [
        ("Request for a January campus drive", "HIGH", "OPEN", "EMAIL", "PES", "Infosys", "Rohan Mehta", -8, -1),
        ("Internship slots for final-year students", "MEDIUM", "IN_PROGRESS", "WEBSITE", "VIT", "Freshworks", "Sneha Kulkarni", -6, 4),
        ("MoU renewal discussion for 2027", "URGENT", "OPEN", "PHONE", "NITT", "Qualcomm India", "Aditya Nair", -12, -3),
        ("Workshop on data engineering", "LOW", "OPEN", "REFERRAL", "COEP", "Thoughtworks", "Ishita Bansal", -3, 12),
        ("Hackathon sponsorship proposal", "HIGH", "IN_PROGRESS", "EVENT", "AU", "Razorpay", "Karthik Raman", -5, 2),
        ("Guest lecture on fintech systems", "MEDIUM", "OPEN", "LINKEDIN", "SPIT", "Zerodha", "Divya Pillai", -2, 9),
        ("Placement drive for 2027 batch", "HIGH", "OPEN", "EMAIL", "DTU", "Tata Consultancy Services", "Nikhil Sethi", -10, 5),
        ("Research collaboration on wireless systems", "MEDIUM", "IN_PROGRESS", "EMAIL", "IIITH", "Qualcomm India", None, -20, 15),
        ("Industry 4.0 lab visit request", "LOW", "RESOLVED", "PHONE", "MIT", "Siemens Technology", "Ananya Ghosh", -30, -20),
        ("Campus hiring feedback session", "MEDIUM", "CLOSED", "EMAIL", "CET", "Persistent Systems", "Vikram Rao", -45, -35),
        ("Summer internship expansion", "HIGH", "OPEN", "EMAIL", "BITS", "Zoho Corporation", "Pooja Desai", -7, -2),
        ("Consulting case competition partnership", "MEDIUM", "OPEN", "EVENT", "JU", "Deloitte India", "Siddharth Jain", -4, 20),
        ("Placement analytics dashboard request", "LOW", "IN_PROGRESS", "WEBSITE", "PES", "Thoughtworks", None, -9, 6),
        ("Faculty development program collaboration", "MEDIUM", "OPEN", "REFERRAL", "NITT", "Bosch Global Software", "Tanvi Shah", -11, 18),
        ("Pre-placement talk scheduling", "HIGH", "OPEN", "EMAIL", "COEP", "Zoho Corporation", "Harish Kumar", -1, 3),
        ("Alumni referral program proposal", "LOW", "RESOLVED", "LINKEDIN", "VIT", "Google India", "Megha Suresh", -25, -10),
        ("Hiring pipeline review — Q1", "URGENT", "IN_PROGRESS", "PHONE", "DTU", "Infosys", "Rahul Bose", -15, 1),
        ("Hackathon mentorship support", "MEDIUM", "OPEN", "EVENT", "SPIT", "L&T Technology Services", "Neha Kapoor", -6, 8),
        ("Campus ambassador program", "LOW", "OPEN", "WEBSITE", "AU", "Zerodha", None, -4, 14),
        ("Internship conversion feedback", "MEDIUM", "CLOSED", "EMAIL", "MIT", "Freshworks", "Shruti Patil", -50, -40),
    ]
    enquiries: list[Enquiry] = []
    for subject, priority, estatus, source, code, company_name, contact_name, created_off, due_off in enquiry_specs:
        company = companies[company_name]
        contact = next((c for c in company.contacts if c.name == contact_name), None) if contact_name else None
        enquiry = Enquiry(
            subject=subject,
            description=f"Inbound {source.lower()} enquiry from {company_name} regarding {subject.lower()}.",
            source=source,
            college_id=colleges[code].id,
            company_id=company.id,
            contact_id=contact.id if contact else None,
            priority=priority,
            status=estatus,
            owner_id=owners[len(enquiries) % len(owners)].id,
            due_date=_d(due_off),
            created_at=_dt(created_off, 9),
        )
        db.add(enquiry)
        enquiries.append(enquiry)
    db.flush()

    followup_count = 0
    for index, enquiry in enumerate(enquiries):
        if enquiry.status in {"RESOLVED", "CLOSED"}:
            db.add(
                FollowUp(
                    enquiry_id=enquiry.id,
                    company_id=enquiry.company_id,
                    college_id=enquiry.college_id,
                    type=["CALL", "EMAIL", "MEETING"][index % 3],
                    notes=f"Closed loop on “{enquiry.subject}”. Shared next steps with the partner.",
                    due_at=_dt(-(26 - index), 11),
                    completed_at=_dt(-(25 - index), 15),
                    status="DONE",
                    owner_id=enquiry.owner_id,
                )
            )
            followup_count += 1
            continue

        if enquiry.status in {"OPEN", "IN_PROGRESS"}:
            overdue = index % 4 == 0
            due = _dt(-RNG.randint(1, 9), 15) if overdue else _dt(RNG.randint(1, 12), 15)
            db.add(
                FollowUp(
                    enquiry_id=enquiry.id,
                    company_id=enquiry.company_id,
                    college_id=enquiry.college_id,
                    type=["CALL", "EMAIL", "MEETING", "VISIT"][index % 4],
                    notes=f"Follow up with {enquiry.company.name} on “{enquiry.subject}”.",
                    due_at=due,
                    status="PENDING",
                    owner_id=enquiry.owner_id,
                )
            )
            followup_count += 1
            if index % 3 == 0:
                db.add(
                    FollowUp(
                        enquiry_id=enquiry.id,
                        company_id=enquiry.company_id,
                        college_id=enquiry.college_id,
                        type="EMAIL",
                        notes="Initial acknowledgement and document request sent.",
                        due_at=_dt(-20 + index, 10),
                        completed_at=_dt(-19 + index, 12),
                        status="DONE",
                        owner_id=enquiry.owner_id,
                    )
                )
                followup_count += 1

    # A few relationship-level follow-ups without an enquiry
    for company_name, day_off, ftype in [
        ("Google India", 6, "MEETING"), ("Deloitte India", -4, "CALL"),
        ("Zerodha", 11, "DEMO"), ("Qualcomm India", 3, "VISIT"),
        ("L&T Technology Services", -2, "EMAIL"),
    ]:
        db.add(
            FollowUp(
                company_id=companies[company_name].id,
                type=ftype,
                notes=f"Relationship check-in with {company_name}.",
                due_at=_dt(day_off, 14),
                status="PENDING",
                owner_id=manager.id,
            )
        )

    # Seed a believable activity trail for the dashboard feed
    activity = [
        ("CREATE", "mou", "Renewed MoU with Zoho Corporation for 12 months", -2, 11),
        ("UPDATE", "enquiry", "Moved “Hackathon sponsorship proposal” to IN_PROGRESS", -1, 16),
        ("UPDATE", "company", "Upgraded Freshworks to PREFERRED tier", -3, 10),
        ("CREATE", "event", "Scheduled Winter Placement Drive at DTU", -4, 9),
        ("CREATE", "engagement", "Recorded “Fintech Product Sprint” engagement", -5, 15),
        ("COMPLETE", "followup", "Completed follow-up with NIT Trichy", -1, 12),
        ("UPDATE", "college", "Updated placement officer for SPIT", -6, 14),
        ("LOGIN", "user", "Ananya Rao signed in", 0, 9),
    ]
    for action, entity, summary, day_off, hour in activity:
        db.add(
            AuditLog(
                actor_id=admin.id, actor_email=admin.email, action=action, entity=entity,
                entity_id=None, summary=summary, created_at=_dt(day_off, hour),
            )
        )

    db.commit()


def ensure_seed(db: Session) -> bool:
    if (db.scalar(select(func.count()).select_from(User)) or 0) > 0:
        return False
    seed(db)
    return True


def reset_and_seed() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
    print("Seeded demo data: 4 users, 12 colleges, 14 companies, 15 MoUs, 15 events, 24 engagements.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the Nexus CCRM database")
    parser.add_argument("--reset", action="store_true", help="drop all tables before seeding")
    args = parser.parse_args()
    if args.reset:
        reset_and_seed()
    else:
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            created = ensure_seed(session)
        print("Seed complete." if created else "Database already contains users; nothing seeded.")
