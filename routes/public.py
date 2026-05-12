"""Patient-facing routes: hospitals -> specialties -> doctors -> slots -> book."""
import secrets
from datetime import date, datetime, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort

from models import db, Hospital, Specialty, Doctor, TimeSlot, Patient, Appointment
from forms import BookingForm, LookupForm

public_bp = Blueprint('public', __name__)


@public_bp.route('/')
def home():
    return render_template(
        'home.html',
        hospital_count=Hospital.query.count(),
        doctor_count=Doctor.query.filter_by(is_active=True).count(),
        specialty_count=Specialty.query.count(),
    )


@public_bp.route('/hospitals')
def hospitals():
    hs = Hospital.query.order_by(Hospital.name).all()
    return render_template('hospitals.html', hospitals=hs)


@public_bp.route('/hospitals/<int:hospital_id>/specialties')
def specialties(hospital_id):
    hospital = Hospital.query.get_or_404(hospital_id)
    # Only specialties that actually have an active doctor at this hospital.
    sps = (db.session.query(Specialty)
           .join(Doctor, Doctor.specialty_id == Specialty.id)
           .filter(Doctor.hospital_id == hospital_id,
                   Doctor.is_active == True)  # noqa: E712
           .distinct()
           .order_by(Specialty.name)
           .all())
    return render_template('specialties.html', hospital=hospital, specialties=sps)


@public_bp.route('/hospitals/<int:hospital_id>/specialties/<int:specialty_id>/doctors')
def doctors(hospital_id, specialty_id):
    hospital = Hospital.query.get_or_404(hospital_id)
    specialty = Specialty.query.get_or_404(specialty_id)
    docs = (Doctor.query
            .filter_by(hospital_id=hospital_id,
                       specialty_id=specialty_id,
                       is_active=True)
            .order_by(Doctor.name)
            .all())
    return render_template('doctors.html', hospital=hospital,
                           specialty=specialty, doctors=docs)


@public_bp.route('/doctors/<int:doctor_id>')
def doctor_availability(doctor_id):
    doctor = Doctor.query.get_or_404(doctor_id)
    if not doctor.is_active:
        abort(404)

    today = date.today()
    selected_str = request.args.get('date')
    selected = today
    if selected_str:
        try:
            selected = datetime.strptime(selected_str, '%Y-%m-%d').date()
        except ValueError:
            selected = today
    if selected < today:
        selected = today

    slots = (TimeSlot.query
             .filter_by(doctor_id=doctor_id, date=selected, is_booked=False)
             .order_by(TimeSlot.start_time)
             .all())

    upcoming_dates = [today + timedelta(days=i) for i in range(14)]
    return render_template('doctor_availability.html',
                           doctor=doctor, slots=slots,
                           selected=selected, today=today,
                           upcoming_dates=upcoming_dates)


@public_bp.route('/book/<int:slot_id>', methods=['GET', 'POST'])
def book(slot_id):
    slot = TimeSlot.query.get_or_404(slot_id)

    if slot.is_booked:
        flash('This slot is no longer available.', 'warning')
        return redirect(url_for('public.doctor_availability', doctor_id=slot.doctor_id))

    if slot.date < date.today():
        flash('Cannot book a past date.', 'danger')
        return redirect(url_for('public.doctor_availability', doctor_id=slot.doctor_id))

    form = BookingForm()
    if form.validate_on_submit():
        # Re-check inside the request transaction in case of a race.
        fresh = TimeSlot.query.filter_by(id=slot_id, is_booked=False).first()
        if not fresh:
            flash('That slot was just booked. Please pick another time.', 'warning')
            return redirect(url_for('public.doctor_availability', doctor_id=slot.doctor_id))

        patient = Patient(
            name=form.name.data.strip(),
            phone=form.phone.data.strip(),
            email=(form.email.data or '').strip() or None,
        )
        db.session.add(patient)
        db.session.flush()  # need patient.id

        # Human-readable reference, unique enough for an MVP.
        ref = f"APT-{datetime.utcnow().year}-{secrets.token_hex(3).upper()}"
        appointment = Appointment(
            reference_code=ref,
            patient_id=patient.id,
            doctor_id=fresh.doctor_id,
            slot_id=fresh.id,
            status='Booked',
        )
        fresh.is_booked = True
        db.session.add(appointment)
        db.session.commit()

        return redirect(url_for('public.confirmation', appointment_id=appointment.id))

    return render_template('book.html', slot=slot, doctor=slot.doctor, form=form)


@public_bp.route('/confirmation/<int:appointment_id>')
def confirmation(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    return render_template('confirmation.html', appointment=appointment)


@public_bp.route('/my-appointments', methods=['GET', 'POST'])
def my_appointments():
    form = LookupForm()
    appointments = None
    if form.validate_on_submit():
        ref = form.reference.data.strip().upper()
        phone = form.phone.data.strip()
        appointments = (Appointment.query
                        .join(Patient, Patient.id == Appointment.patient_id)
                        .filter(Appointment.reference_code == ref,
                                Patient.phone == phone)
                        .all())
        if not appointments:
            flash('No appointments found for that reference and phone.', 'warning')
    return render_template('my_appointments.html',
                           form=form, appointments=appointments)


@public_bp.route('/my-appointments/<int:appointment_id>/cancel', methods=['POST'])
def cancel_my_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)

    # Lightweight ownership check: phone must match the patient on file.
    phone = (request.form.get('phone') or '').strip()
    if not phone or appointment.patient.phone != phone:
        flash('Cancellation failed: phone does not match the booking.', 'danger')
        return redirect(url_for('public.my_appointments'))

    if appointment.status != 'Booked':
        flash('This appointment cannot be cancelled.', 'warning')
        return redirect(url_for('public.my_appointments'))

    if appointment.slot and appointment.slot.date < date.today():
        flash('Past appointments cannot be cancelled.', 'warning')
        return redirect(url_for('public.my_appointments'))

    appointment.status = 'Cancelled'
    if appointment.slot:
        appointment.slot.is_booked = False
    db.session.commit()
    flash(f'Appointment {appointment.reference_code} cancelled.', 'success')
    return redirect(url_for('public.my_appointments'))
