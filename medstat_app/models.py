from django.db import models
from django.contrib.auth.models import User


class Speciality(models.Model):
    name = models.CharField(max_length=255, unique=True, verbose_name='Специальность')
    description = models.TextField(blank=True, verbose_name='Описание')

    class Meta:
        verbose_name = 'Специальность'
        verbose_name_plural = 'Специальности'

    def __str__(self):
        return self.name


class Patient(models.Model):
    GENDER_CHOICES = (
        ('male', 'Мужской'),
        ('female', 'Женский'),
    )

    iin = models.CharField(max_length=12, unique=True, verbose_name='ИИН')
    full_name = models.CharField(max_length=255, verbose_name='ФИО')
    date_of_birth = models.DateField(verbose_name='Дата рождения')
    phone_number = models.CharField(max_length=20, blank=True, verbose_name='Номер телефона')
    gender = models.CharField(
        max_length=10, choices=GENDER_CHOICES, blank=True, verbose_name='Пол'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')

    class Meta:
        verbose_name = 'Пациент'
        verbose_name_plural = 'Пациенты'

    def __str__(self):
        return f"{self.full_name} ({self.iin})"


class Doctor(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, verbose_name='Пользователь'
    )
    speciality = models.ForeignKey(
        Speciality, on_delete=models.PROTECT, verbose_name='Специальность'
    )
    experience_years = models.PositiveIntegerField(default=0, verbose_name='Стаж (лет)')
    phone_number = models.CharField(max_length=20, blank=True, verbose_name='Телефон')
    is_active = models.BooleanField(default=True, verbose_name='Активен')

    class Meta:
        verbose_name = 'Врач'
        verbose_name_plural = 'Врачи'

    def __str__(self):
        return f"{self.user.get_full_name()} — {self.speciality.name}"


class Appointment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Ожидает'),
        ('completed', 'Завершено'),
        ('cancelled', 'Отменено'),
    )

    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, verbose_name='Пациент'
    )
    doctor = models.ForeignKey(
        Doctor, on_delete=models.CASCADE, verbose_name='Врач'
    )
    appointment_date = models.DateTimeField(verbose_name='Дата и время приёма')
    # created_at нужен для группировки по дням в дашборде
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата записи')
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='Статус'
    )
    notes = models.TextField(blank=True, verbose_name='Примечания')
    is_followup = models.BooleanField(default=False, verbose_name='Повторный приём')
    duration_minutes = models.PositiveIntegerField(
        default=30, verbose_name='Длительность (мин)'
    )
    cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, verbose_name='Стоимость'
    )

    class Meta:
        verbose_name = 'Приём'
        verbose_name_plural = 'Приёмы'
        ordering = ['-appointment_date']

    def __str__(self):
        return (
            f"Приём {self.patient.full_name} "
            f"у {self.doctor.user.get_full_name()} "
            f"— {self.appointment_date.strftime('%d.%m.%Y %H:%M')}"
        )
