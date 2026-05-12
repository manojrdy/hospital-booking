"""SQLAlchemy models for the hospital booking MVP."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Hospital(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    address = db.Column(db.String(255))
    phone = db.Column(db.String(40))

    doctors = db.relationship('Doctor', backref='hospital', lazy=True)

    def __repr__(self):
        return f'<Hospital {self.name}>'


class Specialty(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)

    doctors = db.relationship('Doctor', backref='specialty', lazy=True)

    def __repr__(self):
        return f'<Specialty {self.name}>'


class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'), nullable=False)
    specialty_id = db.Column(db.Integer, db.ForeignKey('specialty.id'), nullable=False)
    qualification = db.Column(db.String(120))
    experience_years = db.Column(db.Integer, default=0)
    bio = db.Column(db.Text)
    fee = db.Column(db.Float, default=0.0)
    # is_active = soft-disable; preserves history but hides from new bookings
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    schedules = db.relationship('DoctorSchedule', backref='doctor', lazy=True,
                                cascade='all, delete-orphan')
    leaves = db.relationship('DoctorLeave', backref='doctor', lazy=True,
                             cascade='all, delete-orphan')
    slots = db.relationship('TimeSlot', backref='doctor', lazy=True,
                            cascade='all, delete-orphan')
    appointments = db.relationship('Appointment', backref='doctor', lazy=True,
                                   foreign_keys='Appointment.doctor_id')

    def __repr__(self):
        return f'<Doctor {self.name}>'


class DoctorSchedule(db.Model):
    """Recurring weekly availability. Multiple rows per (doctor, weekday)
    are allowed so doctors can have split shifts (e.g. 9-13 and 14-17)."""
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    weekday = db.Column(db.Integer, nullable=False)  # 0=Mon .. 6=Sun
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    slot_minutes = db.Column(db.Integer, default=30, nullable=False)


class DoctorLeave(db.Model):
    """Specific dates a doctor is unavailable (vacation, conference, etc.)."""
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(255))


class TimeSlot(db.Model):
    """A concrete bookable slot on a real date."""
    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    is_booked = db.Column(db.Boolean, default=False, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('doctor_id', 'date', 'start_time',
                            name='uq_slot_doctor_date_start'),
    )


class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40), nullable=False, index=True)
    email = db.Column(db.String(120))

    appointments = db.relationship('Appointment', backref='patient', lazy=True)


class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reference_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('time_slot.id'), nullable=False)
    # Booked / Cancelled / Completed
    status = db.Column(db.String(20), default='Booked', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    slot = db.relationship('TimeSlot')


class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)
