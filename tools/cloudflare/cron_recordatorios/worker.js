// Worker «zaris-cron-recordatorios»: dispara cada 30 minutos la tarea de confirmación y recordatorio
// de turnos y entradas (POST /api/v1/avisos/mantenimiento/recordatorios).
//
// Existe porque GitHub Actions posterga los crons frecuentes: el workflow `recordatorios.yml`, programado
// cada 30 min, corría una vez por día (historial del 25/11 al 9/12/2026). Los Cron Triggers de Cloudflare
// cumplen el horario. El workflow queda para dispararlo a mano.
//
// La tarea solo actúa entre las 8 y las 22 h de Argentina y es idempotente: una pasada de más no repite
// nada. Lo publica `tools/cloudflare/publicar_cron_worker.py`, que carga el secreto DISPATCHER_TOKEN
// (el mismo valor que la variable DISPATCHER_TOKEN de Railway).
//
// Una pasada con un HTTP distinto de 200 o con municipios en error termina con una excepción: en el panel
// de Cloudflare (Workers → zaris-cron-recordatorios → Logs) la invocación queda marcada como fallida.

const RUTA = "/api/v1/avisos/mantenimiento/recordatorios";

async function pasada(env) {
  if (!env.DISPATCHER_TOKEN) throw new Error("Falta el secreto DISPATCHER_TOKEN del Worker.");
  const res = await fetch(env.API_URL + RUTA, {
    method: "POST",
    headers: { "X-Dispatcher-Token": env.DISPATCHER_TOKEN, "Content-Type": "application/json" },
  });
  const texto = await res.text();
  if (res.status !== 200) throw new Error(`La tarea devolvió HTTP ${res.status}: ${texto.slice(0, 300)}`);
  let cuerpo = {};
  try { cuerpo = JSON.parse(texto); } catch { /* sin detalle: se informa el HTTP */ }
  const { pedidos, segundos, recordatorios, desistidos, fallidos } = cuerpo;
  console.log("Confirmación y recordatorios:", JSON.stringify({ pedidos, segundos, recordatorios, desistidos, fallidos }));
  const conError = cuerpo.con_error || [];
  if (conError.length) throw new Error("Municipios con error: " + conError.join(" | "));
}

export default {
  async scheduled(_evento, env) {
    await pasada(env);
  },
};
