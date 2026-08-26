import os
import sys

# Ensure backend directory is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import SessionLocal, Base, engine
from app.models.user import User, CitizenProfile, UserRole
from app.models.authority import Authority, AuthorityType
from app.models.complaint import Complaint, StatusHistory
from app.models.notification import Notification
from app.models.audit import AuditLog
from app.auth.security import hash_password
from app.utils.crypto import encrypt_pii

# Ensure tables exist
Base.metadata.create_all(bind=engine)

SAMPLE_AUTHORITIES = [
    # Police Stations
    {
        "name": "Central Police Station",
        "authority_type": AuthorityType.POLICE,
        "latitude": 12.9716,
        "longitude": 77.5946,
        "location": "MG Road, City Center",
        "contact": "+91-80-22942222",
        "service_area": "Central Ward & Commercial District [DEMO DATA]"
    },
    {
        "name": "Indiranagar Police Station",
        "authority_type": AuthorityType.POLICE,
        "latitude": 12.9784,
        "longitude": 77.6408,
        "location": "100ft Road, Indiranagar",
        "contact": "+91-80-22942500",
        "service_area": "Indiranagar & Defence Colony [DEMO DATA]"
    },
    {
        "name": "Koramangala Police Station",
        "authority_type": AuthorityType.POLICE,
        "latitude": 12.9352,
        "longitude": 77.6245,
        "location": "80ft Road, Koramangala 4th Block",
        "contact": "+91-80-22942555",
        "service_area": "Koramangala 1st to 8th Blocks [DEMO DATA]"
    },
    {
        "name": "Whitefield Police Station",
        "authority_type": AuthorityType.POLICE,
        "latitude": 12.9698,
        "longitude": 77.7499,
        "location": "ITPL Main Road, Whitefield",
        "contact": "+91-80-22942600",
        "service_area": "Whitefield & IT Corridor [DEMO DATA]"
    },

    # Grama Panchayats
    {
        "name": "Domlur Grama Panchayat",
        "authority_type": AuthorityType.PANCHAYAT,
        "latitude": 12.9609,
        "longitude": 77.6387,
        "location": "Old Airport Road, Domlur",
        "contact": "+91-80-25270000",
        "service_area": "Domlur Village & Amarjyothi Layout [DEMO DATA]"
    },
    {
        "name": "Bellandur Grama Panchayat",
        "authority_type": AuthorityType.PANCHAYAT,
        "latitude": 12.9260,
        "longitude": 77.6762,
        "location": "Bellandur Gate, Outer Ring Road",
        "contact": "+91-80-25740000",
        "service_area": "Bellandur, Green Glen & Lake Area [DEMO DATA]"
    },
    {
        "name": "Varthur Grama Panchayat",
        "authority_type": AuthorityType.PANCHAYAT,
        "latitude": 12.9406,
        "longitude": 77.7410,
        "location": "Varthur Main Road, Near Lake",
        "contact": "+91-80-28530000",
        "service_area": "Varthur, Balagere & Sorahunase [DEMO DATA]"
    },
    {
        "name": "Kadugodi Grama Panchayat",
        "authority_type": AuthorityType.PANCHAYAT,
        "latitude": 12.9982,
        "longitude": 77.7600,
        "location": "Kadugodi Circle, Station Road",
        "contact": "+91-80-28450000",
        "service_area": "Kadugodi & Belathur [DEMO DATA]"
    },

    # PWD Divisions
    {
        "name": "BBMP PWD Division - East",
        "authority_type": AuthorityType.PWD,
        "latitude": 12.9784,
        "longitude": 77.6408,
        "location": "Indiranagar Division Office",
        "contact": "+91-80-22221111",
        "service_area": "Indiranagar, HAL, Old Airport Road [DEMO DATA]"
    },
    {
        "name": "BBMP PWD Division - South",
        "authority_type": AuthorityType.PWD,
        "latitude": 12.9250,
        "longitude": 77.5838,
        "location": "Jayanagar Division Office",
        "contact": "+91-80-22221112",
        "service_area": "Jayanagar, JP Nagar, Koramangala [DEMO DATA]"
    },
    {
        "name": "BBMP PWD Division - North",
        "authority_type": AuthorityType.PWD,
        "latitude": 13.0350,
        "longitude": 77.5970,
        "location": "Hebbal Division Office",
        "contact": "+91-80-22221113",
        "service_area": "Hebbal, Yelahanka, Thanisandra [DEMO DATA]"
    },
    {
        "name": "BBMP PWD Division - West",
        "authority_type": AuthorityType.PWD,
        "latitude": 12.9716,
        "longitude": 77.5510,
        "location": "Rajajinagar Division Office",
        "contact": "+91-80-22221114",
        "service_area": "Rajajinagar, Vijayanagar, Basaveshwaranagar [DEMO DATA]"
    },

    # Municipal Corporations / Wards
    {
        "name": "BBMP Municipal Ward - Shivajinagar",
        "authority_type": AuthorityType.MUNICIPAL,
        "latitude": 12.9849,
        "longitude": 77.6009,
        "location": "Shivajinagar Ward Office",
        "contact": "+91-80-22660001",
        "service_area": "Shivajinagar, Frazer Town, Richards Town [DEMO DATA]"
    },
    {
        "name": "BBMP Municipal Ward - Koramangala",
        "authority_type": AuthorityType.MUNICIPAL,
        "latitude": 12.9352,
        "longitude": 77.6245,
        "location": "Koramangala Ward Office",
        "contact": "+91-80-22660002",
        "service_area": "Koramangala, HSR Layout, Madiwala [DEMO DATA]"
    },
    {
        "name": "BBMP Municipal Ward - Whitefield",
        "authority_type": AuthorityType.MUNICIPAL,
        "latitude": 12.9698,
        "longitude": 77.7499,
        "location": "Whitefield Ward Office",
        "contact": "+91-80-22660003",
        "service_area": "Whitefield, Marathahalli, Kadugodi [DEMO DATA]"
    },
    {
        "name": "BBMP Municipal Ward - Yelahanka",
        "authority_type": AuthorityType.MUNICIPAL,
        "latitude": 13.1004,
        "longitude": 77.5963,
        "location": "Yelahanka Ward Office",
        "contact": "+91-80-22660004",
        "service_area": "Yelahanka, Jakkur, Thanisandra [DEMO DATA]"
    },
]

SAMPLE_USERS = [
    {
        "username": "citizen_arpitha",
        "password": "CitizenPass123!",
        "role": UserRole.CITIZEN,
        "name": "Arpitha Rao",
        "phone": "+91-9845012345",
        "email": "arpitha.rao@example.com"
    },
    {
        "username": "officer_vikram",
        "password": "PolicePass123!",
        "role": UserRole.POLICE,
        "name": "Inspector Vikram Sharma",
        "phone": "+91-9480801001",
        "email": "vikram.police@securecity.gov.in"
    },
    {
        "username": "officer_gowda",
        "password": "PanchayatPass123!",
        "role": UserRole.PANCHAYAT,
        "name": "Panchayat Officer H. Gowda",
        "phone": "+91-9480802002",
        "email": "gowda.panchayat@securecity.gov.in"
    },
    {
        "username": "officer_pwd",
        "password": "PwdPass123@",
        "role": UserRole.PWD,
        "name": "PWD Engineer Ramesh Kumar",
        "phone": "+91-9480803003",
        "email": "ramesh.pwd@securecity.gov.in"
    },
    {
        "username": "officer_municipal",
        "password": "Municipal123#",
        "role": UserRole.MUNICIPAL,
        "name": "Municipal Commissioner Priya Nair",
        "phone": "+91-9480804004",
        "email": "priya.municipal@securecity.gov.in"
    },
    {
        "username": "admin_karnataka",
        "password": "AdminPass123!",
        "role": UserRole.ADMIN,
        "name": "State Governance Commissioner",
        "phone": "+91-80-22220000",
        "email": "admin@securecity.gov.in"
    },
    # Secondary demo aliases
    {
        "username": "citizen_user",
        "password": "Citizen123!",
        "role": UserRole.CITIZEN,
        "name": "Rahul Verma",
        "phone": "+91-9845099999",
        "email": "rahul.verma@example.com"
    },
    {
        "username": "police_officer",
        "password": "Police123!",
        "role": UserRole.POLICE,
        "name": "Sub-Inspector Suresh",
        "phone": "+91-9480801002",
        "email": "suresh.police@securecity.gov.in"
    },
    {
        "username": "panchayat_officer",
        "password": "Panchayat123!",
        "role": UserRole.PANCHAYAT,
        "name": "Panchayat Officer Manjunath",
        "phone": "+91-9480802003",
        "email": "manjunath.panchayat@securecity.gov.in"
    },
    {
        "username": "admin_user",
        "password": "Admin123!",
        "role": UserRole.ADMIN,
        "name": "City Commissioner Office",
        "phone": "+91-80-22220001",
        "email": "admin2@securecity.gov.in"
    }
]


def seed_database():
    """Seeds sample authorities, demo users, and sample initial complaints for all 4 departments."""
    db = SessionLocal()
    try:
        print("[*] Seeding Secure City Authorities (Police, Panchayat, PWD, Municipal)...")
        for auth_data in SAMPLE_AUTHORITIES:
            existing = db.query(Authority).filter(Authority.name == auth_data["name"]).first()
            if not existing:
                auth = Authority(**auth_data)
                db.add(auth)
                print(f"  + Added Authority: {auth_data['name']} ({auth_data['authority_type'].value})")

        db.flush()

        print("\n[*] Seeding Demo Users...")
        user_map = {}
        for u in SAMPLE_USERS:
            existing_user = db.query(User).filter(User.username == u["username"]).first()
            if not existing_user:
                new_user = User(
                    username=u["username"],
                    password_hash=hash_password(u["password"]),
                    role=u["role"]
                )
                db.add(new_user)
                db.flush()

                if u["role"] == UserRole.CITIZEN:
                    profile = CitizenProfile(
                        user_id=new_user.id,
                        encrypted_name=encrypt_pii(u["name"]),
                        encrypted_phone=encrypt_pii(u["phone"]),
                        encrypted_email=encrypt_pii(u["email"])
                    )
                    db.add(profile)
                print(f"  + Added User: {u['username']} (Role: {u['role'].value})")
                user_map[u["username"]] = new_user
            else:
                user_map[u["username"]] = existing_user

        db.flush()

        print("\n[*] Seeding Demonstration Complaints for all 4 departments...")

        # 1. Police sample complaint
        c_pol = db.query(Complaint).filter(Complaint.complaint_id == "POL-2026-00001").first()
        if not c_pol:
            police_auth = db.query(Authority).filter(Authority.name == "Indiranagar Police Station").first()
            arpitha = user_map.get("citizen_arpitha")
            c1 = Complaint(
                complaint_id="POL-2026-00001",
                citizen_id=arpitha.id if arpitha else None,
                complaint_type="Law and Order",
                category="Theft",
                description="Bicycle stolen from apartment parking area near 12th Main.",
                latitude=12.9784,
                longitude=77.6408,
                location_name="12th Main Road, Indiranagar",
                authority_type="Police",
                authority_id=police_auth.id if police_auth else None,
                status="Investigation in Progress",
                severity="High",
                police_involvement=True,
                ai_summary="Complaint Type: Law and Order | Category: Theft | Department: Police | Severity: High | Police Involvement Required: Yes",
                identity_disclosed=False
            )
            db.add(c1)
            db.flush()
            h1 = StatusHistory(complaint_id=c1.id, old_status="Case Generated", new_status="Acknowledged", remarks="Officer assigned to inspect parking CCTV footage.")
            h2 = StatusHistory(complaint_id=c1.id, old_status="Acknowledged", new_status="Investigation in Progress", remarks="Suspect images retrieved from cameras.")
            db.add_all([h1, h2])
            n1 = Notification(user_id=arpitha.id, complaint_id=c1.id, message="Your case POL-2026-00001 is currently under investigation by the Police.", is_read=False)
            db.add(n1)
            aud1 = AuditLog(complaint_id=c1.id, action="Complaint created", user_role="Citizen", details="POL-2026-00001 submitted by citizen")
            db.add(aud1)

        # 2. Civic/Panchayat sample complaint
        c_civ = db.query(Complaint).filter(Complaint.complaint_id == "CIV-2026-00001").first()
        if not c_civ:
            panch_auth = db.query(Authority).filter(Authority.name == "Domlur Grama Panchayat").first()
            arpitha = user_map.get("citizen_arpitha")
            c2 = Complaint(
                complaint_id="CIV-2026-00001",
                citizen_id=arpitha.id if arpitha else None,
                complaint_type="Civic",
                category="Street Light",
                description="Street light pole #44 dark and flickering for past 3 days.",
                latitude=12.9609,
                longitude=77.6387,
                location_name="Amarjyothi Layout, Domlur",
                authority_type="Panchayat",
                authority_id=panch_auth.id if panch_auth else None,
                status="In Progress",
                severity="Low",
                police_involvement=False,
                ai_summary="Complaint Type: Civic | Category: Street Light | Department: Panchayat | Severity: Low | Police Involvement Required: No",
                identity_disclosed=False
            )
            db.add(c2)
            db.flush()
            h3 = StatusHistory(complaint_id=c2.id, old_status="Submitted", new_status="Acknowledged", remarks="Complaint acknowledged by Domlur Grama Panchayat.")
            h4 = StatusHistory(complaint_id=c2.id, old_status="Acknowledged", new_status="In Progress", remarks="Electrical repair team dispatched.")
            db.add_all([h3, h4])
            n2 = Notification(user_id=arpitha.id, complaint_id=c2.id, message="Your civic complaint CIV-2026-00001 is currently in progress.", is_read=False)
            db.add(n2)
            aud2 = AuditLog(complaint_id=c2.id, action="Complaint created", user_role="Citizen", details="CIV-2026-00001 created by citizen")
            db.add(aud2)

        # 3. PWD sample complaint
        c_pwd = db.query(Complaint).filter(Complaint.complaint_id == "PWD-2026-00001").first()
        if not c_pwd:
            pwd_auth = db.query(Authority).filter(Authority.name == "BBMP PWD Division - East").first()
            arpitha = user_map.get("citizen_arpitha")
            c3 = Complaint(
                complaint_id="PWD-2026-00001",
                citizen_id=arpitha.id if arpitha else None,
                complaint_type="Infrastructure",
                category="Pothole",
                description="Large pothole near hospital entrance on 100ft road causing accidents and vehicle damage.",
                latitude=12.9784,
                longitude=77.6408,
                location_name="100ft Road near Apollo Hospital, Indiranagar",
                authority_type="PWD",
                authority_id=pwd_auth.id if pwd_auth else None,
                status="Site Inspection",
                severity="High",
                police_involvement=False,
                ai_summary="Complaint Type: Infrastructure | Category: Pothole | Department: PWD | Severity: High | Police Involvement Required: No",
                identity_disclosed=False
            )
            db.add(c3)
            db.flush()
            h5 = StatusHistory(complaint_id=c3.id, old_status="PWD Assigned", new_status="Received", remarks="PWD Division East received the complaint.")
            h6 = StatusHistory(complaint_id=c3.id, old_status="Received", new_status="Site Inspection", remarks="Engineer dispatched for site inspection.")
            db.add_all([h5, h6])
            if arpitha:
                n3 = Notification(user_id=arpitha.id, complaint_id=c3.id, message="Your PWD complaint PWD-2026-00001 is under site inspection.", is_read=False)
                db.add(n3)
            aud3 = AuditLog(complaint_id=c3.id, action="PWD Complaint created", user_role="Citizen", details="PWD-2026-00001 submitted by citizen")
            db.add(aud3)

        # 4. Municipal sample complaint
        c_mun = db.query(Complaint).filter(Complaint.complaint_id == "MUN-2026-00001").first()
        if not c_mun:
            mun_auth = db.query(Authority).filter(Authority.name == "BBMP Municipal Ward - Koramangala").first()
            arpitha = user_map.get("citizen_arpitha")
            c4 = Complaint(
                complaint_id="MUN-2026-00001",
                citizen_id=arpitha.id if arpitha else None,
                complaint_type="Municipal Services",
                category="Garbage Collection",
                description="Garbage not collected for 5 days in our apartment complex. Overflowing bins causing health hazard.",
                latitude=12.9352,
                longitude=77.6245,
                location_name="80ft Road, Koramangala 4th Block",
                authority_type="Municipal",
                authority_id=mun_auth.id if mun_auth else None,
                status="Action Started",
                severity="Medium",
                police_involvement=False,
                ai_summary="Complaint Type: Municipal Services | Category: Garbage Collection | Department: Municipal | Severity: Medium | Police Involvement Required: No",
                identity_disclosed=False
            )
            db.add(c4)
            db.flush()
            h7 = StatusHistory(complaint_id=c4.id, old_status="Municipal Assigned", new_status="Received", remarks="Municipal ward office received complaint.")
            h8 = StatusHistory(complaint_id=c4.id, old_status="Received", new_status="Inspection", remarks="Sanitation inspector visited the site.")
            h9 = StatusHistory(complaint_id=c4.id, old_status="Inspection", new_status="Action Started", remarks="Garbage collection vehicle dispatched.")
            db.add_all([h7, h8, h9])
            if arpitha:
                n4 = Notification(user_id=arpitha.id, complaint_id=c4.id, message="Your Municipal complaint MUN-2026-00001 — garbage collection team dispatched.", is_read=False)
                db.add(n4)
            aud4 = AuditLog(complaint_id=c4.id, action="Municipal Complaint created", user_role="Citizen", details="MUN-2026-00001 submitted by citizen")
            db.add(aud4)

        db.commit()
        print("\n[SUCCESS] Demo seed data for all 4 departments successfully inserted!")
        print("\nDemo Login Credentials:")
        print("  Citizen:   citizen_arpitha / CitizenPass123!")
        print("  Police:    officer_vikram  / PolicePass123!")
        print("  Panchayat: officer_gowda   / PanchayatPass123!")
        print("  PWD:       officer_pwd     / PwdPass123@")
        print("  Municipal: officer_municipal / Municipal123#")
        print("  Admin:     admin_karnataka / AdminPass123!")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Error seeding database: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
