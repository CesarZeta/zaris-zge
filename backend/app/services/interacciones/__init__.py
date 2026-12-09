"""Vecino 360: todo lo que una persona o una empresa tuvo con el municipio, en un solo servicio.

Lo usan la ficha del vecino y de la empresa (backoffice), y en las fases siguientes el portal del
vecino y el tablero de Datos. Spec: planes/superpowers/specs/2026-11-24-vecino-360-design.md
"""
from app.services.interacciones.alcance import CODIGO_MODULO, TIPOS, Alcance, alcance_vecino, resolver_alcance
from app.services.interacciones.fuentes import Sujeto
from app.services.interacciones.servicio import listar_interacciones

__all__ = ["CODIGO_MODULO", "TIPOS", "Alcance", "Sujeto", "alcance_vecino", "listar_interacciones", "resolver_alcance"]
