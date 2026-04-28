"""
Запуск:
    python manage.py shell < seed.py
или
    python manage.py runscript seed   (если установлен django-extensions)

Создаёт:
  - 10 специальностей
  - 15 врачей (User + Doctor), пароль у каждого: Doctor1234!
  - 250-300 пациентов
  - ~500 записей (Appointment)
"""

import random
from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from faker import Faker

from medstat_app.models import Speciality, Patient, Doctor, Appointment

fake = Faker('ru_RU')
Faker.seed(42)
random.seed(42)

# ── 1. Специальности ─────────────────────────────────────────────────────────

SPECIALITIES = [
    ('Кардиология',      'Диагностика и лечение заболеваний сердца и сосудов'),
    ('Неврология',       'Заболевания нервной системы'),
    ('Терапия',          'Общая терапия и первичный приём'),
    ('Педиатрия',        'Лечение детей и подростков'),
    ('Хирургия',         'Оперативное лечение'),
    ('Дерматология',     'Заболевания кожи'),
    ('Офтальмология',    'Болезни глаз'),
    ('Ортопедия',        'Опорно-двигательный аппарат'),
    ('Гинекология',      'Женское здоровье'),
    ('Эндокринология',   'Гормональные нарушения и диабет'),
]

print('Создаём специальности...')
speciality_objs = []
for name, desc in SPECIALITIES:
    obj, _ = Speciality.objects.get_or_create(name=name, defaults={'description': desc})
    speciality_objs.append(obj)
print(f'  Специальностей: {len(speciality_objs)}')


# ── 2. Врачи ─────────────────────────────────────────────────────────────────

DOCTOR_PASSWORD = 'Doctor1234!'

DOCTOR_NAMES = [
    ('Александр', 'Петров'),
    ('Сергей',    'Иванов'),
    ('Дмитрий',   'Сидоров'),
    ('Андрей',    'Козлов'),
    ('Михаил',    'Новиков'),
    ('Елена',     'Смирнова'),
    ('Ольга',     'Попова'),
    ('Наталья',   'Лебедева'),
    ('Ирина',     'Морозова'),
    ('Татьяна',   'Волкова'),
    ('Алексей',   'Соколов'),
    ('Николай',   'Зайцев'),
    ('Павел',     'Орлов'),
    ('Виктор',    'Макаров'),
    ('Анна',      'Федорова'),
]

print('Создаём врачей...')
doctor_objs = []
for i, (first, last) in enumerate(DOCTOR_NAMES):
    username = f'doctor_{last.lower()}_{i+1}'
    user, created = User.objects.get_or_create(
        username=username,
        defaults={
            'first_name': first,
            'last_name':  last,
            'email':      f'{username}@medstat.kz',
        }
    )
    if created:
        user.set_password(DOCTOR_PASSWORD)
        user.save()

    speciality = speciality_objs[i % len(speciality_objs)]
    doctor, _ = Doctor.objects.get_or_create(
        user=user,
        defaults={
            'speciality':       speciality,
            'experience_years': random.randint(3, 30),
            'phone_number':     fake.phone_number(),
            'is_active':        True,
        }
    )
    doctor_objs.append(doctor)

print(f'  Врачей: {len(doctor_objs)}')
print(f'  Пароль для всех врачей: {DOCTOR_PASSWORD}')


# ── 3. Пациенты ──────────────────────────────────────────────────────────────

NUM_PATIENTS = 275

print(f'Создаём {NUM_PATIENTS} пациентов...')

def random_iin():
    """Генерирует уникальный 12-значный ИИН."""
    while True:
        iin = ''.join([str(random.randint(0, 9)) for _ in range(12)])
        if not Patient.objects.filter(iin=iin).exists():
            return iin

patient_objs = []
for _ in range(NUM_PATIENTS):
    gender = random.choice(['male', 'female'])
    if gender == 'male':
        full_name = fake.last_name_male() + ' ' + fake.first_name_male() + ' ' + fake.middle_name_male()
    else:
        full_name = fake.last_name_female() + ' ' + fake.first_name_female() + ' ' + fake.middle_name_female()

    dob = fake.date_of_birth(minimum_age=1, maximum_age=85)

    patient = Patient.objects.create(
        iin=random_iin(),
        full_name=full_name,
        date_of_birth=dob,
        phone_number=fake.phone_number()[:20],
        gender=gender,
    )
    patient_objs.append(patient)

print(f'  Пациентов создано: {len(patient_objs)}')


# ── 4. Записи (Appointment) ───────────────────────────────────────────────────

NUM_APPOINTMENTS = 500

print(f'Создаём ~{NUM_APPOINTMENTS} записей...')

STATUS_WEIGHTS = ['pending'] * 2 + ['completed'] * 6 + ['cancelled'] * 2
now = timezone.now()

appointments_to_create = []

# Сначала делаем первичные приёмы для всех пациентов
for patient in patient_objs:
    doctor = random.choice(doctor_objs)
    days_ago = random.randint(1, 180)
    appt_date = now - timedelta(days=days_ago, hours=random.randint(0, 8), minutes=random.choice([0, 15, 30, 45]))

    appointments_to_create.append(Appointment(
        patient=patient,
        doctor=doctor,
        appointment_date=appt_date,
        status=random.choice(STATUS_WEIGHTS),
        notes=fake.sentence(nb_words=8) if random.random() > 0.4 else '',
        is_followup=False,
        duration_minutes=random.choice([15, 20, 30, 45, 60]),
        cost=random.choice([3000, 5000, 7000, 8000, 10000, 12000, 15000]),
    ))

# Добавляем повторные приёмы чтобы добрать до ~500
remaining = NUM_APPOINTMENTS - len(patient_objs)
followup_patients = random.choices(patient_objs, k=remaining)

for patient in followup_patients:
    doctor = random.choice(doctor_objs)
    days_ago = random.randint(1, 90)
    appt_date = now - timedelta(days=days_ago, hours=random.randint(0, 8), minutes=random.choice([0, 15, 30, 45]))

    appointments_to_create.append(Appointment(
        patient=patient,
        doctor=doctor,
        appointment_date=appt_date,
        status=random.choice(STATUS_WEIGHTS),
        notes=fake.sentence(nb_words=6) if random.random() > 0.5 else '',
        is_followup=True,
        duration_minutes=random.choice([15, 20, 30, 45, 60]),
        cost=random.choice([3000, 5000, 7000, 8000, 10000, 12000, 15000]),
    ))

Appointment.objects.bulk_create(appointments_to_create)
print(f'  Записей создано: {len(appointments_to_create)}')

# ── Итог ─────────────────────────────────────────────────────────────────────

print()
print('=' * 50)
print('Готово!')
print(f'  Специальностей : {Speciality.objects.count()}')
print(f'  Врачей         : {Doctor.objects.count()}')
print(f'  Пациентов      : {Patient.objects.count()}')
print(f'  Записей        : {Appointment.objects.count()}')
followup = Appointment.objects.filter(is_followup=True).count()
total    = Appointment.objects.count()
print(f'  Повторных      : {followup} ({round(followup/total*100, 1)}%)')
print()
print('Логины врачей:')
for d in Doctor.objects.select_related('user', 'speciality').all():
    print(f'  {d.user.username:35s} | {d.user.get_full_name():25s} | {d.speciality.name}')
print(f'\nПароль для всех: {DOCTOR_PASSWORD}')
print('=' * 50)
