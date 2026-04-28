import json
from datetime import timedelta
from collections import defaultdict
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .models import Patient, Doctor, Appointment


# ──────────────────────────────────────────────
# Авторизация
# ──────────────────────────────────────────────

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect('medstat:dashboard')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('medstat:login')


# ──────────────────────────────────────────────
# Дашборд — главная аналитика клиники
# ──────────────────────────────────────────────

@login_required
def dashboard_view(request):
    twenty_one_days_ago = timezone.now() - timedelta(days=21)

    # 1. Приёмы по дням (по дате приёма за последние 21 день)
    daily_appointments = (
        Appointment.objects
        .filter(appointment_date__gte=twenty_one_days_ago)
        .annotate(date=TruncDate('appointment_date'))
        .values('date')
        .annotate(count=Count('id'))
        .order_by('date')
    )
    dates  = [obj['date'].strftime('%d.%m') for obj in daily_appointments]
    counts = [obj['count'] for obj in daily_appointments]

    # 2. Статусы приёмов
    STATUS_LABELS = {
        'pending':   'Ожидает',
        'completed': 'Завершён',
        'cancelled': 'Отменён',
    }
    status_data = (
        Appointment.objects
        .values('status')
        .annotate(count=Count('id'))
    )
    doughnut_labels = [STATUS_LABELS.get(s['status'], s['status']) for s in status_data]
    doughnut_counts = [s['count'] for s in status_data]

    # 3. Нагрузка по специальностям
    speciality_load = (
        Appointment.objects
        .values('doctor__speciality__name')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    speciality_labels = [s['doctor__speciality__name'] or '—' for s in speciality_load]
    speciality_counts = [s['count'] for s in speciality_load]

    # 4. Средняя нагрузка на одного врача по специальности
    doctor_load = (
        Appointment.objects
        .values('doctor__speciality__name', 'doctor__id')
        .annotate(count=Count('id'))
    )
    spec_doctor_counts = defaultdict(list)
    for row in doctor_load:
        spec_doctor_counts[row['doctor__speciality__name']].append(row['count'])
    avg_load_labels = list(spec_doctor_counts.keys())
    avg_load_values = [
        round(sum(v) / len(v), 1) for v in spec_doctor_counts.values()
    ]

    # 5. Повторные приёмы
    total_appointments = Appointment.objects.count()
    followup_count     = Appointment.objects.filter(is_followup=True).count()
    followup_percent   = (
        round(followup_count / total_appointments * 100, 1) if total_appointments else 0
    )

    # 6. Сводные числа
    context = {
        'dates_json':             json.dumps(dates),
        'counts_json':            json.dumps(counts),
        'doughnut_labels_json':   json.dumps(doughnut_labels),
        'doughnut_counts_json':   json.dumps(doughnut_counts),
        'speciality_labels_json': json.dumps(speciality_labels),
        'speciality_counts_json': json.dumps(speciality_counts),
        'avg_load_labels_json':   json.dumps(avg_load_labels),
        'avg_load_values_json':   json.dumps(avg_load_values),
        'total_patients':         Patient.objects.count(),
        'total_doctors':          Doctor.objects.filter(is_active=True).count(),
        'pending_appointments':   Appointment.objects.filter(status='pending').count(),
        'total_appointments':     total_appointments,
        'followup_count':         followup_count,
        'followup_percent':       followup_percent,
    }
    return render(request, 'dashboard.html', context)


# ──────────────────────────────────────────────
# Список приёмов
# ──────────────────────────────────────────────

@login_required
def appointment_list_view(request):
    appointments = Appointment.objects.select_related(
        'patient', 'doctor__user', 'doctor__speciality'
    ).order_by('-appointment_date')

    status_filter = request.GET.get('status', '')
    doctor_filter = request.GET.get('doctor_id', '')
    iin_filter    = request.GET.get('iin', '').strip()
    followup_only = request.GET.get('followup', '')

    if status_filter:
        appointments = appointments.filter(status=status_filter)
    if doctor_filter:
        appointments = appointments.filter(doctor_id=doctor_filter)
    if iin_filter:
        appointments = appointments.filter(patient__iin__icontains=iin_filter)
    if followup_only == '1':
        appointments = appointments.filter(is_followup=True)

    # AJAX JSON
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        data = []
        for appt in appointments[:50]:
            data.append({
                'id':               appt.id,
                'patient_iin':      appt.patient.iin,
                'patient_name':     appt.patient.full_name,
                'doctor_name':      appt.doctor.user.get_full_name(),
                'speciality':       appt.doctor.speciality.name,
                'appointment_date': appt.appointment_date.strftime('%d.%m.%Y %H:%M'),
                'status':           appt.get_status_display(),
                'status_key':       appt.status,
                'is_followup':      appt.is_followup,
                'cost':             str(appt.cost),
            })
        return JsonResponse({'appointments': data})

    paginator   = Paginator(appointments, 20)
    page_obj    = paginator.get_page(request.GET.get('page', 1))
    doctors     = Doctor.objects.select_related('user', 'speciality').filter(is_active=True)

    context = {
        'page_obj':      page_obj,
        'doctors':       doctors,
        'status_filter': status_filter,
        'doctor_filter': doctor_filter,
        'iin_filter':    iin_filter,
        'followup_only': followup_only,
    }
    return render(request, 'appointment_list.html', context)




@login_required
def appointment_create_view(request):
    doctors = Doctor.objects.select_related('user', 'speciality').filter(is_active=True)

    if request.method == 'POST':
        iin         = request.POST.get('iin', '').strip()
        full_name   = request.POST.get('full_name', '').strip()
        phone       = request.POST.get('phone', '').strip()
        dob         = request.POST.get('date_of_birth', '').strip()
        gender      = request.POST.get('gender', '').strip()
        doctor_id   = request.POST.get('doctor_id', '').strip()
        date_time   = request.POST.get('date_time', '').strip()
        notes       = request.POST.get('notes', '')
        is_followup = request.POST.get('is_followup') == 'on'
        cost        = request.POST.get('cost', '0').strip() or '0'

        error = None
        if not iin or not doctor_id or not date_time:
            error = 'Заполните обязательные поля: ИИН, врач, дата и время.'

        if not error:
            try:
                appointment_date = parse_datetime(date_time)
                if appointment_date is None:
                    raise ValueError("Неверный формат даты")

                patient_defaults = {
                    'full_name':    full_name or 'Не указано',
                    'phone_number': phone,
                    'gender':       gender,
                    'date_of_birth': dob or '2000-01-01',
                }
                patient, created = Patient.objects.get_or_create(
                    iin=iin,
                    defaults=patient_defaults,
                )

                if not created and full_name:
                    updated = False
                    if patient.full_name != full_name:
                        patient.full_name = full_name
                        updated = True
                    if phone and patient.phone_number != phone:
                        patient.phone_number = phone
                        updated = True
                    if updated:
                        patient.save()

                if not is_followup:
                    is_followup = Appointment.objects.filter(patient=patient).exists()

                Appointment.objects.create(
                    patient=patient,
                    doctor_id=doctor_id,
                    appointment_date=appointment_date,
                    notes=notes,
                    is_followup=is_followup,
                    cost=cost,
                )
                return redirect('medstat:appointment_list')  # ← только при успехе

            except Exception as e:
                error = f'Ошибка при сохранении: {e}'

        # при ошибке — возвращаем форму с сообщением
        return render(request, 'appointment_create.html', {
            'doctors': doctors,
            'error': error,
        })

    # GET-запрос
    return render(request, 'appointment_create.html', {'doctors': doctors})