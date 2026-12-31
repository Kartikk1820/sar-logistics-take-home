import { Component, ElementRef, computed, inject, input, output, signal, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { EnquiryApi, fieldErrors } from '../../core/enquiry.api';
import { addDays } from '../../core/format';
import { Enquiry, EnquiryMeta } from '../../core/models';

@Component({
  selector: 'app-enquiry-form',
  imports: [ReactiveFormsModule],
  templateUrl: './enquiry-form.html',
})
export class EnquiryForm {
  readonly meta = input.required<EnquiryMeta>();
  readonly saved = output<Enquiry>();

  private readonly api = inject(EnquiryApi);
  private readonly dlg = viewChild.required<ElementRef<HTMLDialogElement>>('dlg');
  protected readonly errors = signal<Record<string, string>>({});
  protected readonly saving = signal(false);

  protected readonly form = inject(NonNullableFormBuilder).group({
    customer_name: ['', [Validators.required, Validators.maxLength(120)]],
    contact_name: ['', Validators.required],
    contact_phone: [''],
    contact_email: ['', Validators.email],
    mode: ['Air' as 'Air' | 'Sea', Validators.required],
    direction: ['Export'],
    origin: ['', Validators.required],
    destination: ['', Validators.required],
    volume_value: [null as number | null, [Validators.required, Validators.min(0.01)]],
    volume_unit: ['kg', Validators.required],
    follow_up_date: ['', Validators.required],
    notes: [''],
  });

  private readonly value = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });
  protected readonly mode = computed(() => this.value().mode ?? 'Air');
  protected readonly ports = computed(() => this.meta().ports[this.mode()]);
  protected readonly units = computed(() => this.meta().volume_units[this.mode()]);
  protected readonly existing = computed(() => {
    const name = (this.value().customer_name ?? '').trim().toLowerCase();
    return !!name && this.meta().customers.some((c) => c.toLowerCase() === name);
  });

  constructor() {
    // Switching mode changes the code format and the volume unit.
    this.form.controls.mode.valueChanges.subscribe((m) => {
      this.form.patchValue({ volume_unit: this.meta().volume_units[m][0].value, origin: '', destination: '' });
    });
  }

  open() {
    const m = this.meta();
    this.form.reset({
      mode: 'Air', direction: 'Export', volume_unit: 'kg',
      follow_up_date: addDays(m.today, 2), customer_name: '', contact_name: '', contact_phone: '', contact_email: '',
      origin: '', destination: '', volume_value: null, notes: '',
    });
    this.errors.set({});
    this.dlg().nativeElement.showModal();
  }

  close() {
    this.dlg().nativeElement.close();
  }

  protected invalid(name: string): boolean {
    const c = this.form.get(name);
    return !!this.errors()[name] || !!(c && c.invalid && c.touched);
  }

  protected submit() {
    this.form.markAllAsTouched();
    if (this.form.invalid) return;
    const v = this.form.getRawValue();
    this.saving.set(true);
    this.api.create({ ...v, origin: v.origin.toUpperCase(), destination: v.destination.toUpperCase(), volume_value: String(v.volume_value) } as Partial<Enquiry>).subscribe({
      next: (e) => { this.saving.set(false); this.close(); this.saved.emit(e); },
      error: (err) => { this.saving.set(false); this.errors.set(fieldErrors(err)); },
    });
  }
}
