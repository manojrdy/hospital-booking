"""WTForms form classes for both patient and admin flows."""
from flask_wtf import FlaskForm
from wtforms import (StringField, IntegerField, FloatField, TextAreaField,
                     SelectField, PasswordField, DateField, TimeField,
                     BooleanField)
from wtforms.validators import (DataRequired, Email, Optional, NumberRange,
                                Length)


class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])


class HospitalForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(max=120)])
    address = StringField('Address', validators=[Optional(), Length(max=255)])
    phone = StringField('Phone', validators=[Optional(), Length(max=40)])


class SpecialtyForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(max=120)])


class DoctorForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(max=120)])
    hospital_id = SelectField('Hospital', coerce=int, validators=[DataRequired()])
    specialty_id = SelectField('Specialty', coerce=int, validators=[DataRequired()])
    qualification = StringField('Qualification', validators=[Optional(), Length(max=120)])
    experience_years = IntegerField('Experience (years)',
                                    validators=[Optional(), NumberRange(min=0, max=80)],
                                    default=0)
    bio = TextAreaField('Bio', validators=[Optional()])
    fee = FloatField('Consultation Fee',
                     validators=[Optional(), NumberRange(min=0)],
                     default=0.0)
    is_active = BooleanField('Active', default=True)


class ScheduleForm(FlaskForm):
    weekday = SelectField('Weekday', coerce=int, choices=[
        (0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'),
        (3, 'Thursday'), (4, 'Friday'), (5, 'Saturday'), (6, 'Sunday'),
    ])
    start_time = TimeField('Start time', validators=[DataRequired()])
    end_time = TimeField('End time', validators=[DataRequired()])
    slot_minutes = IntegerField('Slot duration (minutes)',
                                validators=[DataRequired(),
                                            NumberRange(min=5, max=240)],
                                default=30)


class LeaveForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()])
    reason = StringField('Reason', validators=[Optional(), Length(max=255)])


class GenerateSlotsForm(FlaskForm):
    days_ahead = IntegerField('Days Ahead',
                              validators=[DataRequired(),
                                          NumberRange(min=1, max=90)],
                              default=14)


class BookingForm(FlaskForm):
    name = StringField('Your Name', validators=[DataRequired(), Length(max=120)])
    phone = StringField('Phone', validators=[DataRequired(), Length(max=40)])
    email = StringField('Email (optional)',
                        validators=[Optional(), Email(), Length(max=120)])


class LookupForm(FlaskForm):
    reference = StringField('Booking Reference', validators=[DataRequired()])
    phone = StringField('Phone', validators=[DataRequired()])
