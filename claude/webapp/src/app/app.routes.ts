import { Routes } from '@angular/router';
import { DiagramComponent } from './diagram';

export const routes: Routes = [
  { path: '', pathMatch: 'full', component: DiagramComponent },
  { path: 'module/:name', component: DiagramComponent },
  { path: '**', redirectTo: '' },
];
