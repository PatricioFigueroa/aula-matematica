import { test, expect } from '@playwright/test';
const activity = { id:'im7-u2-l7-a3', title:'Vueltas a la pista', lesson:7, oa:'OA 8', representation:'tablas', alignment:'Relaciones proporcionales', blocks:[{type:'text',text:'Completa la tabla.'},{type:'table',caption:'Vueltas y distancia',headers:['Vueltas','Distancia'],rows:[['1','400']]}],url:'https://example.org/recurso',author:'Autor',license:'CC BY',modified:false };
test('searches, displays the source and prepares the activity for print', async ({ page }) => {
  await page.route('**/actividades', route => route.fulfill({json:{activities:[activity]}}));
  await page.route('**/actividades/im7-u2-l7-a3', route => route.fulfill({json:activity}));
  await page.route('**/buscar', route => route.fulfill({json:{status:'found',message:'Encontrada',activity_id:activity.id,evidence:'Usa una tabla de distancias.',candidate_ids:[activity.id]}}));
  await page.goto('/');
  await page.getByLabel('Describe tu búsqueda').fill('vueltas a la pista');
  await page.getByRole('button',{name:'Buscar actividad'}).click();
  await expect(page.getByRole('heading',{name:'Vueltas a la pista.'})).toBeVisible();
  await expect(page.getByText('Usa una tabla de distancias.')).toBeVisible();
  await page.emulateMedia({media:'print'});
  await expect(page.getByText('ESPACIO PARA DESARROLLAR')).toBeVisible();
  await expect(page.getByLabel('Describe tu búsqueda')).toBeHidden();
  await expect(page.getByText('https://example.org/recurso')).toBeVisible();
});
test('catalog remains available when search is degraded', async ({page}) => {
  await page.route('**/actividades', route => route.fulfill({json:{activities:[activity]}}));
  await page.route('**/buscar', route => route.fulfill({json:{status:'degraded',message:'Servicio no disponible',activity_id:null,evidence:null,candidate_ids:[]}}));
  await page.goto('/');
  await page.getByLabel('Describe tu búsqueda').fill('tablas');
  await page.getByRole('button',{name:'Buscar actividad'}).click();
  await page.getByRole('button',{name:'Explorar el catálogo'}).click();
  await page.getByRole('button',{name:/Vueltas a la pista/}).click();
  await expect(page.getByRole('heading',{name:'Vueltas a la pista.'})).toBeVisible();
});

test('real activity prints on one A4 page', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'desktop');
  const { readFileSync } = await import('node:fs');
  const catalog = JSON.parse(readFileSync('../data/catalog.json', 'utf8'));
  await page.route('**/actividades', route => route.fulfill({ json: catalog }));
  await page.goto('/');
  await page.getByRole('button', { name: /Explorar catálogo/ }).click();
  await page.getByRole('button', { name: /Vueltas a la pista/ }).click();
  await expect(page.getByRole('heading', { name: 'Vueltas a la pista.' })).toBeVisible();
  const pdf = await page.pdf({ format: 'A4', printBackground: true, preferCSSPageSize: true });
  expect(pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)?.length).toBe(1);
});
