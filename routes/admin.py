"""Admin-facing routes: hospitals, specialties, doctors, schedules, appointments."""
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session)
from sqlalchemy.exc import IntegrityError

from models import (db, Hospital, Specialty, Doctor, DoctorSchedule, DoctorLeave,
                    TimeSlot, Appointment, AdminUser)
from forms import (LoginForm, HospitalForm, SpecialtyForm, DoctorForm,
                   ScheduleForm, LeaveForm, GenerateSlotsForm)

admin_bp = Blueprint('admin', __name__)


def login_required(fn):
    @wraps(fn)
    def wrap(*args, **kwargs):
        if not session.get('admin_user_id'):
            return redirect(url_for('admin.login', next=request.path))
        return fn(*args, **kwargs)
    return wrap


# ---------- Auth ----------
@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = AdminUser.query.filter_by(username=form.username.data.strip()).first()
        if user and user.check_password(form.password.data):
            session['admin_user_id'] = user.id
            session['admin_username'] = user.username
            flash('Logged in.', 'success')
            return redirect(request.args.get('next') or url_for('admin.dashboard'))
        flash('Invalid credentials.', 'danger')
    return render_template('admin/login.html', form=form)


@admin_bp.route('/logout')
def logout():
    session.pop('admin_user_id', None)
    session.pop('admin_username', None)
    flash('Logged out.', 'info')
    return redirect(url_for('public.home'))


# ---------- Dashboard ----------
@admin_bp.route('/')
@login_required
def dashboard():
    today = date.today()
    todays_appointments = (Appointment.query
                           .join(TimeSlot, Appointment.slot_id == TimeSlot.id)
                           .filter(TimeSlot.date == today)
                           .order_by(TimeSlot.start_time)
                           .all())
    upcoming_count = (Appointment.query
                      .join(TimeSlot, Appointment.slot_id == TimeSlot.id)
                      .filter(TimeSlot.date > today,
                              Appointment.status == 'Booked')
                      .count())
    return render_template('admin/dashboard.html',
                           hospital_count=Hospital.query.count(),
                           specialty_count=Specialty.query.count(),
                           doctor_count=Doctor.query.count(),
                           active_doctor_count=Doctor.query.filter_by(is_active=True).count(),
                           today_count=len(todays_appointments),
                           upcoming_count=upcoming_count,
                           todays_appointments=todays_appointments,
                           today=today)


# ---------- Hospitals ----------
@admin_bp.route('/hospitals')
@login_required
def hospitals():
    return render_template('admin/hospitals.html',
                           hospitals=Hospital.query.order_by(Hospital.name).all())


@admin_bp.route('/hospitals/new', methods=['GET', 'POST'])
@login_required
def hospital_new():
    form = HospitalForm()
    if form.validate_on_submit():
        h = Hospital(name=form.name.data.strip(),
                     address=form.address.data,
                     phone=form.phone.data)
        db.session.add(h)
        db.session.commit()
        flash('Hospital added.', 'success')
        return redirect(url_for('admin.hospitals'))
    return render_template('admin/hospital_form.html', form=form, mode='New')


@admin_bp.route('/hospitals/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def hospital_edit(id):
    h = Hospital.query.get_or_404(id)
    form = HospitalForm(obj=h)
    if form.validate_on_submit():
        h.name = form.name.data.strip()
        h.address = form.address.data
        h.phone = form.phone.data
        db.session.commit()
        flash('Hospital updated.', 'success')
        return redirect(url_for('admin.hospitals'))
    return render_template('admin/hospital_form.html', form=form, mode='Edit')


@admin_bp.route('/hospitals/<int:id>/delete', methods=['POST'])
@login_required
def hospital_delete(id):
    h = Hospital.query.get_or_404(id)
    if h.doctors:
        flash('Cannot delete: hospital still has doctors.', 'danger')
        return redirect(url_for('admin.hospitals'))
    db.session.delete(h)
    db.session.commit()
    flash('Hospital deleted.', 'success')
    return redirect(url_for('admin.hospitals'))


# ---------- Specialties ----------
@admin_bp.route('/specialties')
@login_required
def specialties():
    return render_template('admin/specialties.html',
                           specialties=Specialty.query.order_by(Specialty.name).all())


@admin_bp.route('/specialties/new', methods=['GET', 'POST'])
@login_required
def specialty_new():
    form = SpecialtyForm()
    if form.validate_on_submit():
        s = Specialty(name=form.name.data.strip())
        db.session.add(s)
        try:
            db.session.commit()
            flash('Specialty added.', 'success')
        except IntegrityError:
            db.session.rollback()
            flash('A specialty with that name already exists.', 'danger')
        return redirect(url_for('admin.specialties'))
    return render_template('admin/specialty_form.html', form=form, mode='New')


@admin_bp.route('/specialties/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def specialty_edit(id):
    s = Specialty.query.get_or_404(id)
    form = SpecialtyForm(obj=s)
    if form.validate_on_submit():
        s.name = form.name.data.strip()
        try:
            db.session.commit()
            flash('Specialty updated.', 'success')
        except IntegrityError:
            db.session.rollback()
            flash('A specialty with that name already exists.', 'danger')
        return redirect(url_for('admin.specialties'))
    return render_template('admin/specialty_form.html', form=form, mode='Edit')


@admin_bp.route('/specialties/<int:id>/delete', methods=['POST'])
@login_required
def specialty_delete(id):
    s = Specialty.query.get_or_404(id)
    if s.doctors:
        flash('Cannot delete: specialty has doctors.', 'danger')
        return redirect(url_for('admin.specialties'))
    db.session.delete(s)
    db.session.commit()
    flash('Specialty deleted.', 'success')
    return redirect(url_for('admin.specialties'))


# ---------- Doctors ----------
@admin_bp.route('/doctors')
@login_required
def doctors():
    return render_template('admin/doctors.html',
                           doctors=Doctor.query.order_by(Doctor.name).all())


def _populate_doctor_choices(form):
    form.hospital_id.choices = [(h.id, h.name) for h in
                                Hospital.query.order_by(Hospital.name).all()]
    form.specialty_id.choices = [(s.id, s.name) for s in
                                 Specialty.query.order_by(Specialty.name).all()]


@admin_bp.route('/doctors/new', methods=['GET', 'POST'])
@login_required
def doctor_new():
    form = DoctorForm()
    _populate_doctor_choices(form)
    if not form.hospital_id.choices or not form.specialty_id.choices:
        flash('Add at least one hospital and one specialty before creating a doctor.',
              'warning')
        return redirect(url_for('admin.doctors'))
    if form.validate_on_submit():
        d = Doctor(
            name=form.name.data.strip(),
            hospital_id=form.hospital_id.data,
            specialty_id=form.specialty_id.data,
            qualification=form.qualification.data,
            experience_years=form.experience_years.data or 0,
            bio=form.bio.data,
            fee=form.fee.data or 0.0,
            is_active=form.is_active.data,
        )
        db.session.add(d)
        db.session.commit()
        flash('Doctor added.', 'success')
        return redirect(url_for('admin.doctors'))
    return render_template('admin/doctor_form.html', form=form, mode='New')


@admin_bp.route('/doctors/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def doctor_edit(id):
    d = Doctor.query.get_or_404(id)
    form = DoctorForm(obj=d)
    _populate_doctor_choices(form)
    if form.validate_on_submit():
        d.name = form.name.data.strip()
        d.hospital_id = form.hospital_id.data
        d.specialty_id = form.specialty_id.data
        d.qualification = form.qualification.data
        d.experience_years = form.experience_years.data or 0
        d.bio = form.bio.data
        d.fee = form.fee.data or 0.0
        d.is_active = form.is_active.data
        db.session.commit()
        flash('Doctor updated.', 'success')
        return redirect(url_for('admin.doctors'))
    return render_template('admin/doctor_form.html', form=form, mode='Edit', doctor=d)


@admin_bp.route('/doctors/<int:id>/toggle', methods=['POST'])
@login_required
def doctor_toggle(id):
    d = Doctor.query.get_or_404(id)
    d.is_active = not d.is_active
    db.session.commit()
    flash(f"Doctor {'activated' if d.is_active else 'deactivated'}.", 'success')
    return redirect(url_for('admin.doctors'))


# ---------- Schedules + leaves + slot generation ----------
@admin_bp.route('/doctors/<int:id>/schedule', methods=['GET', 'POST'])
@login_required
def doctor_schedule(id):
    doctor = Doctor.query.get_or_404(id)
    form = ScheduleForm()
    leave_form = LeaveForm()
    gen_form = GenerateSlotsForm()

    if form.validate_on_submit():
        if form.start_time.data >= form.end_time.data:
            flash('Start time must be before end time.', 'danger')
        else:
            db.session.add(DoctorSchedule(
                doctor_id=doctor.id,
                weekday=form.weekday.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                slot_minutes=form.slot_minutes.data,
            ))
            db.session.commit()
            flash('Schedule entry added.', 'success')
            return redirect(url_for('admin.doctor_schedule', id=doctor.id))

    schedules = (DoctorSchedule.query
                 .filter_by(doctor_id=doctor.id)
                 .order_by(DoctorSchedule.weekday, DoctorSchedule.start_time)
                 .all())
    leaves = (DoctorLeave.query
              .filter_by(doctor_id=doctor.id)
              .order_by(DoctorLeave.date)
              .all())
    weekday_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
    return render_template('admin/schedules.html',
                           doctor=doctor, schedules=schedules,
                           form=form, leaves=leaves, leave_form=leave_form,
                           gen_form=gen_form, weekday_names=weekday_names)


@admin_bp.route('/schedules/<int:id>/delete', methods=['POST'])
@login_required
def schedule_delete(id):
    s = DoctorSchedule.query.get_or_404(id)
    doctor_id = s.doctor_id
    db.session.delete(s)
    db.session.commit()
    flash('Schedule entry deleted. (Existing generated slots are unaffected.)', 'info')
    return redirect(url_for('admin.doctor_schedule', id=doctor_id))


@admin_bp.route('/doctors/<int:id>/leave', methods=['POST'])
@login_required
def doctor_leave_add(id):
    doctor = Doctor.query.get_or_404(id)
    form = LeaveForm()
    if form.validate_on_submit():
        existing = DoctorLeave.query.filter_by(doctor_id=doctor.id,
                                               date=form.date.data).first()
        if existing:
            flash('A leave is already recorded for that date.', 'warning')
        else:
            db.session.add(DoctorLeave(
                doctor_id=doctor.id,
                date=form.date.data,
                reason=form.reason.data,
            ))
            # Drop only unbooked slots on that date; preserve booked ones so
            # admin can decide how to reach those patients.
            TimeSlot.query.filter_by(doctor_id=doctor.id,
                                     date=form.date.data,
                                     is_booked=False).delete()
            db.session.commit()
            flash('Leave added. Unbooked slots on that date were removed.', 'success')
    else:
        flash('Could not add leave (invalid date).', 'danger')
    return redirect(url_for('admin.doctor_schedule', id=doctor.id))


@admin_bp.route('/leaves/<int:id>/delete', methods=['POST'])
@login_required
def doctor_leave_delete(id):
    leave = DoctorLeave.query.get_or_404(id)
    doctor_id = leave.doctor_id
    db.session.delete(leave)
    db.session.commit()
    flash('Leave removed. Re-generate slots if you want availability back.', 'info')
    return redirect(url_for('admin.doctor_schedule', id=doctor_id))


@admin_bp.route('/doctors/<int:id>/generate-slots', methods=['POST'])
@login_required
def generate_slots(id):
    doctor = Doctor.query.get_or_404(id)
    form = GenerateSlotsForm()
    days_ahead = form.days_ahead.data if form.validate_on_submit() else 14

    schedules = DoctorSchedule.query.filter_by(doctor_id=doctor.id).all()
    if not schedules:
        flash('No schedule defined yet — add a weekly schedule first.', 'warning')
        return redirect(url_for('admin.doctor_schedule', id=doctor.id))

    by_weekday = {}
    for s in schedules:
        by_weekday.setdefault(s.weekday, []).append(s)

    leave_dates = {l.date for l in
                   DoctorLeave.query.filter_by(doctor_id=doctor.id).all()}

    today = date.today()
    created = 0
    for offset in range(days_ahead):
        d = today + timedelta(days=offset)
        if d in leave_dates:
            continue
        wd = d.weekday()
        for sched in by_weekday.get(wd, []):
            cur = datetime.combine(d, sched.start_time)
            end_dt = datetime.combine(d, sched.end_time)
            step = timedelta(minutes=sched.slot_minutes)
            while cur + step <= end_dt:
                slot_end = (cur + step).time()
                exists = TimeSlot.query.filter_by(
                    doctor_id=doctor.id, date=d, start_time=cur.time()
                ).first()
                if not exists:
                    db.session.add(TimeSlot(
                        doctor_id=doctor.id,
                        date=d,
                        start_time=cur.time(),
                        end_time=slot_end,
                        is_booked=False,
                    ))
                    created += 1
                cur += step
    db.session.commit()
    flash(f'Generated {created} new slot(s) for the next {days_ahead} days.',
          'success')
    return redirect(url_for('admin.doctor_schedule', id=doctor.id))


# ---------- Appointments (day-wise) ----------
@admin_bp.route('/appointments')
@login_required
def appointments():
    today = date.today()
    selected_str = request.args.get('date')
    selected = today
    if selected_str:
        try:
            selected = datetime.strptime(selected_str, '%Y-%m-%d').date()
        except ValueError:
            selected = today
    appts = (Appointment.query
             .join(TimeSlot, Appointment.slot_id == TimeSlot.id)
             .filter(TimeSlot.date == selected)
             .order_by(TimeSlot.start_time)
             .all())
    return render_template('admin/appointments.html',
                           appointments=appts, selected=selected)


@admin_bp.route('/appointments/<int:id>/cancel', methods=['POST'])
@login_required
def appointment_cancel(id):
    a = Appointment.query.get_or_404(id)
    target_date = a.slot.date if a.slot else date.today()
    if a.status == 'Booked':
        a.status = 'Cancelled'
        if a.slot:
            a.slot.is_booked = False
        db.session.commit()
        flash('Appointment cancelled.', 'success')
    else:
        flash('Already cancelled or completed.', 'info')
    return redirect(url_for('admin.appointments', date=target_date.isoformat()))


@admin_bp.route('/appointments/<int:id>/complete', methods=['POST'])
@login_required
def appointment_complete(id):
    a = Appointment.query.get_or_404(id)
    target_date = a.slot.date if a.slot else date.today()
    if a.status == 'Booked':
        a.status = 'Completed'
        db.session.commit()
        flash('Marked as completed.', 'success')
    else:
        flash('Cannot complete this appointment.', 'info')
    return redirect(url_for('admin.appointments', date=target_date.isoformat()))
