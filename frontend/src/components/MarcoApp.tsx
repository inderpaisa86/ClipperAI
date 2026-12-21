"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";

import {
  guardarCompacto,
  leerCompacto,
  leerCompactoServidor,
  suscribirCompacto,
} from "@/lib/navegacion/preferencia";

import { BarraSuperior } from "./BarraSuperior";
import { Cabecera } from "./Cabecera";

/**
 * Marco común de la aplicación: sidebar, barra superior y área de trabajo. Vive en el layout raíz para que el
 * estado del sidebar se conserve al navegar entre pantallas.
 */
export function MarcoApp({ children }: Readonly<{ children: ReactNode }>) {
  const compacto = useSyncExternalStore(suscribirCompacto, leerCompacto, leerCompactoServidor);
  const [movil, setMovil] = useState<{ abierto: boolean; ruta: string | null }>({
    abierto: false,
    ruta: null,
  });
  const ruta = usePathname();
  // El panel móvil se cierra solo al cambiar de ruta: un estado abierto de otra ruta no cuenta.
  const movilAbierto = movil.abierto && movil.ruta === ruta;

  useEffect(() => {
    if (!movilAbierto) return;
    function alPulsarTecla(evento: KeyboardEvent) {
      if (evento.key === "Escape") setMovil({ abierto: false, ruta });
    }
    window.addEventListener("keydown", alPulsarTecla);
    return () => window.removeEventListener("keydown", alPulsarTecla);
  }, [movilAbierto, ruta]);

  function cerrarMovil() {
    setMovil({ abierto: false, ruta });
  }

  return (
    <div className="marco" data-compacto={compacto ? "true" : undefined}>
      <Cabecera
        compacto={compacto}
        onAlternarCompacto={() => guardarCompacto(!compacto)}
        movilAbierto={movilAbierto}
        onCerrarMovil={cerrarMovil}
      />
      {movilAbierto && <button type="button" className="marco-velo" aria-label="Cerrar el menú" onClick={cerrarMovil} />}
      <div className="marco-principal">
        <BarraSuperior menuAbierto={movilAbierto} onAbrirMenu={() => setMovil({ abierto: true, ruta })} />
        {children}
      </div>
    </div>
  );
}
