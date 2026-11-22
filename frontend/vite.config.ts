import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({ plugins: [react()], server: { fs: { allow: ['..'] }, proxy: { '/buscar': 'http://localhost:8000', '/actividades': 'http://localhost:8000' } } });
