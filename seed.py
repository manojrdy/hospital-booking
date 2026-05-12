"""Wipes the database and seeds it with demo hospitals, specialties,
doctors, schedules, and slots. Also creates a default admin user.

Run: python seed.py

Environment variables:
  ADMIN_USERNAME   (default: 'admin')
  ADMIN_PASSWORD   (default: 'admin123' — CHANGE THIS BEFORE DEPLOYING)
"""
import os
from datetime import time, date, datetime, timedelta

from app import create_app
from models import (db, Hospital, Specialty, Doctor, DoctorSchedule,
                    TimeSlot, AdminUser)

app = create_app()

with app.app_context():
    db.drop_all()
    db.create_all()

    # ---- Admin user (credentials from env, with dev defaults) ----
    admin_username = os.environ.get('ADMIN_USERNAME', 'admin')
    admin_password = os.environ.get('ADMIN_PASSWORD', 'admin123')
    if admin_password == 'admin123':
        print('[seed] WARNING: using default admin password "admin123". '
              'Set ADMIN_PASSWORD env var before deploying.')
    admin = AdminUser(username=admin_username)
    admin.set_password(admin_password)
    db.session.add(admin)

    # ---- Hospitals ----
    h1 = Hospital(name='Hospital1',
                  address='Nellore', phone='+1-555-0101')
    h2 = Hospital(name='Hospital2',
                  address='44 Park Avenue', phone='+1-555-0202')
    h3 = Hospital(name='Hospital3',
                  address='8 Greenwood Lane', phone='+1-555-0303')
    db.session.add_all([h1, h2, h3])

    # ---- Specialties ----
    sp_names = ['Cardiology', 'Dermatology', 'Pediatrics',
                'Orthopedics', 'ENT', 'General Medicine']
    specs = [Specialty(name=n) for n in sp_names]
    db.session.add_all(specs)
    db.session.flush()
    sp = {s.name: s for s in specs}

    # ---- Doctors ----
    doctors_data = [
        ('Dr. Anil Sharma',  h1, sp['Cardiology'],       'MBBS, MD (Cardiology)', 15, 800),
        ('Dr. Priya Verma',  h1, sp['Dermatology'],      'MBBS, MD (Derm)',        9, 500),
        ('Dr. Rohit Singh',  h1, sp['Pediatrics'],       'MBBS, MD (Peds)',       12, 600),
        ('Dr. Meera Iyer',   h2, sp['Cardiology'],       'MBBS, DM (Cardio)',     20, 1200),
        ('Dr. Karan Patel',  h2, sp['Orthopedics'],      'MBBS, MS (Ortho)',      11, 900),
        ('Dr. Nisha Rao',    h2, sp['ENT'],              'MBBS, MS (ENT)',         8, 600),
        ('Dr. Suresh Kumar', h2, sp['General Medicine'], 'MBBS, MD',              14, 400),
        ('Dr. Ananya Das',   h3, sp['Dermatology'],      'MBBS, DDVL',             6, 450),
        ('Dr. Vikram Joshi', h3, sp['Pediatrics'],       'MBBS, DCH',             10, 500),
        ('Dr. Lina Bose',    h3, sp['General Medicine'], 'MBBS',                   4, 300),
    ]

    doctors = []
    for name, hosp, spec, qual, exp, fee in doctors_data:
        d = Doctor(name=name, hospital=hosp, specialty=spec,
                   qualification=qual, experience_years=exp,
                   fee=fee, is_active=True,
                   bio=f'Experienced {spec.name} consultant with {exp} years of practice.')
        db.session.add(d)
        doctors.append(d)
    db.session.flush()

    # ---- Schedules: Mon-Fri 09:00-13:00; Mon/Wed/Fri also 14:00-17:00 ----
    for d in doctors:
        for wd in range(0, 5):  # Monday..Friday
            db.session.add(DoctorSchedule(
                doctor=d, weekday=wd,
                start_time=time(9, 0), end_time=time(13, 0),
                slot_minutes=30,
            ))
            if wd in (0, 2, 4):
                db.session.add(DoctorSchedule(
                    doctor=d, weekday=wd,
                    start_time=time(14, 0), end_time=time(17, 0),
                    slot_minutes=30,
                ))
    db.session.commit()

    # ---- Concrete slots for the next 14 days ----
    DAYS = 14
    today = date.today()
    for d in doctors:
        scheds = DoctorSchedule.query.filter_by(doctor_id=d.id).all()
        by_wd = {}
        for s in scheds:
            by_wd.setdefault(s.weekday, []).append(s)
        for offset in range(DAYS):
            day = today + timedelta(days=offset)
            for s in by_wd.get(day.weekday(), []):
                cur = datetime.combine(day, s.start_time)
                end_dt = datetime.combine(day, s.end_time)
                step = timedelta(minutes=s.slot_minutes)
                while cur + step <= end_dt:
                    slot_end = (cur + step).time()
                    db.session.add(TimeSlot(
                        doctor_id=d.id, date=day,
                        start_time=cur.time(), end_time=slot_end,
                        is_booked=False,
                    ))
                    cur += step
    db.session.commit()

    print('Seed complete.')
    print(f'  Hospitals:   {Hospital.query.count()}')
    print(f'  Specialties: {Specialty.query.count()}')
    print(f'  Doctors:     {Doctor.query.count()}')
    print(f'  Time slots:  {TimeSlot.query.count()}')
    print(f'  Admin login: {admin_username} / {"<from $ADMIN_PASSWORD>" if admin_password != "admin123" else "admin123"}')
