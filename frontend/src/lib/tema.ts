// El tema es la clase `dark` de <html>. `index.html` la trae puesta: sin elegir nada, es el oscuro.
const CLAVE = "theme";
const { classList } = document.documentElement;

export function recuperarTema() {
  try {
    classList.toggle("dark", localStorage.getItem(CLAVE) !== "light");
  } catch {
    // El navegador no deja guardar nada: se queda el oscuro.
  }
}

export function cambiarTema() {
  const oscuro = classList.toggle("dark");
  try {
    localStorage.setItem(CLAVE, oscuro ? "dark" : "light");
  } catch {
    // Dura hasta que se cierre la página.
  }
}
