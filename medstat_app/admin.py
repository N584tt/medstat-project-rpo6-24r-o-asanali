from django.contrib import admin
from .models import Speciality, Patient, Doctor, Appointment


@admin.register(Speciality)
class SpecialityAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'iin', 'phone_number', 'gender', 'date_of_birth', 'created_at')
    search_fields = ('full_name', 'iin', 'phone_number')
    list_filter = ('gender',)
    ordering = ('-created_at',)


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ('get_full_name', 'speciality', 'experience_years', 'phone_number', 'is_active')
    search_fields = ('user__first_name', 'user__last_name', 'speciality__name')
    list_filter = ('speciality', 'is_active')
    ordering = ('speciality',)

    def get_full_name(self, obj):
        return obj.user.get_full_name()
    get_full_name.short_description = 'ФИО врача'


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        'patient', 'doctor', 'get_speciality',
        'appointment_date', 'status', 'is_followup', 'cost'
    )
    list_filter = ('status', 'is_followup', 'doctor__speciality')
    search_fields = ('patient__full_name', 'patient__iin', 'doctor__user__last_name')
    ordering = ('-appointment_date',)
    readonly_fields = ('created_at',)

    def get_speciality(self, obj):
        return obj.doctor.speciality.name
    get_speciality.short_description = 'Специальность'