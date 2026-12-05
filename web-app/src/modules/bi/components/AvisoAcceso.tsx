// Aviso de acceso de los tableros de Datos: el motivo lo da el servidor (p. ej. una cuenta
// recortada a su gestión que no tiene gestión en su ficha de agente; spec Vecino 360 §8.1b).
export function AvisoAcceso({ texto }: { texto: string }) {
  return (
    <div style={{
      background: 'var(--surface-100)', border: '1px solid var(--border-primary)',
      borderRadius: 12, padding: '36px 28px', textAlign: 'center',
      color: 'var(--fg-2)', maxWidth: 560, margin: '12px auto',
    }}>
      <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem', fontWeight: 600, color: 'var(--fg-1)', marginBottom: 8 }}>
        No hay datos para mostrarte
      </div>
      <p style={{ fontSize: '0.88rem', lineHeight: 1.5, margin: 0 }}>{texto}</p>
    </div>
  )
}
