import { ApplicationConfig, inject, provideAppInitializer, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter, withComponentInputBinding, withHashLocation } from '@angular/router';
import { routes } from './app.routes';
import { Landscape } from './landscape';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideHttpClient(),
    // The diagrams are fetched again at each page load, before the first route is displayed.
    provideAppInitializer(() => inject(Landscape).load()),
    // Hash routing: the app works behind any static server.
    provideRouter(routes, withHashLocation(), withComponentInputBinding()),
  ],
};
