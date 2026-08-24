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
    }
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
    """Seeds sample authorities, demo users, and sample initial complaints."""
    db = SessionLocal()
    try:
        print("[*] Seeding Secure City Authorities...")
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

        print("\n[*] Seeding Initial Demonstration Complaints...")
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
                identity_disclosed=False
            )
            db.add(c1)
            db.flush()

            h1 = StatusHistory(complaint_id=c1.id, old_status="Case Generated", new_status="Acknowledged", remarks="Officer assigned to inspect parking CCTV footage.")
            h2 = StatusHistory(complaint_id=c1.id, old_status="Acknowledged", new_status="Investigation in Progress", remarks="Suspect images retrieved from cameras.")
            db.add_all([h1, h2])

            n1 = Notification(
                user_id=arpitha.id,
                complaint_id=c1.id,
                message="Your case POL-2026-00001 is currently under investigation by the Police.",
                is_read=False
            )
            db.add(n1)

            aud1 = AuditLog(complaint_id=c1.id, action="Complaint created", user_role="Citizen", details="POL-2026-00001 submitted by citizen")
            aud2 = AuditLog(complaint_id=c1.id, action="Status changed", user_role="Police Official", details="Status updated to Investigation in Progress")
            db.add_all([aud1, aud2])

        # 2. Civic sample complaint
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
                identity_disclosed=False
            )
            db.add(c2)
            db.flush()

            h3 = StatusHistory(complaint_id=c2.id, old_status="Submitted", new_status="Acknowledged", remarks="Complaint acknowledged by Domlur Grama Panchayat.")
            h4 = StatusHistory(complaint_id=c2.id, old_status="Acknowledged", new_status="In Progress", remarks="Electrical repair team dispatched.")
            db.add_all([h3, h4])

            n2 = Notification(
                user_id=arpitha.id,
                complaint_id=c2.id,
                message="Your civic complaint CIV-2026-00001 is currently in progress.",
                is_read=False
            )
            db.add(n2)

            aud3 = AuditLog(complaint_id=c2.id, action="Complaint created", user_role="Citizen", details="CIV-2026-00001 created by citizen")
            aud4 = AuditLog(complaint_id=c2.id, action="Status changed", user_role="Panchayat Official", details="Status updated to In Progress")
            db.add_all([aud3, aud4])

        db.commit()
        print("\n[SUCCESS] Demo seed data successfully inserted!")
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Error seeding database: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
