import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  acreditarReservaQR, cancelarReserva, confirmarReserva, crearReserva, listarReservas, marcarAsistio,
} from '../api/agendaApi'
import type { ReservaCreatePayload } from '../types/agenda'
import type { CancelarConCausaBody } from '../../turnos/types/turno'

export function useReservas(idEvento: number | null) {
  return useQuery({
    queryKey: ['agenda', 'reservas', idEvento],
    queryFn:  () => listarReservas(idEvento as number),
    enabled:  idEvento != null,
  })
}

function invalidate(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ['agenda'] })
  // Entradas usa este mismo modal: sus tarjetas muestran el cupo, que cambia al cancelar o reservar.
  qc.invalidateQueries({ queryKey: ['entradas'] })
}

export function useCrearReserva(idEvento: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (p: ReservaCreatePayload) => crearReserva(idEvento, p),
    onSuccess:  () => invalidate(qc),
  })
}

export function useMarcarAsistio() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (idReserva: number) => marcarAsistio(idReserva),
    onSuccess:  () => invalidate(qc),
  })
}

export function useCancelarReserva() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ idReserva, ...body }: { idReserva: number } & CancelarConCausaBody) =>
      cancelarReserva(idReserva, body),
    onSuccess:  () => invalidate(qc),
  })
}

/** «Confirmó» (spec §4.6): invalida lo mismo que cancelar. */
export function useConfirmarReserva() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (idReserva: number) => confirmarReserva(idReserva),
    onSuccess:  () => invalidate(qc),
  })
}

export function useAcreditarQR() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (qrCodigo: string) => acreditarReservaQR(qrCodigo),
    onSuccess:  () => invalidate(qc),
  })
}
