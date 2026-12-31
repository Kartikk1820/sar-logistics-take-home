import { Component, DestroyRef, ElementRef, effect, inject, input, viewChild } from '@angular/core';
import { Chart, ChartConfiguration, registerables } from 'chart.js';

Chart.register(...registerables);
Chart.defaults.font.family = getComputedStyle(document.documentElement).getPropertyValue('--font') || 'sans-serif';
Chart.defaults.color = '#566577';

/** Thin wrapper: re-creates the Chart.js chart whenever the config signal changes. */
@Component({
  selector: 'app-chart',
  template: `<div class="chart-box" [style.height.px]="height()">
    <canvas #canvas role="img" [attr.aria-label]="label()"></canvas>
  </div>`,
  styles: `.chart-box { position: relative; width: 100%; }`,
})
export class ChartComponent {
  readonly config = input.required<ChartConfiguration>();
  readonly height = input(260);
  readonly label = input('Chart');
  private readonly canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');
  private chart?: Chart;

  constructor() {
    effect(() => {
      const cfg = this.config();
      const el = this.canvas().nativeElement;
      this.chart?.destroy();
      this.chart = new Chart(el, { ...cfg, options: { responsive: true, maintainAspectRatio: false, ...cfg.options } });
    });
    inject(DestroyRef).onDestroy(() => this.chart?.destroy());
  }
}
