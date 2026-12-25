// Tourne dans le fil audio du navigateur. Rassemble le son du micro en blocs de
// 64 ms, en entiers 16 bits, le format attendu par backend/app/voix/ecouter.py.
const TAILLE = 1024;

class Micro extends AudioWorkletProcessor {
  bloc = new Int16Array(TAILLE);
  rempli = 0;

  process([entree]) {
    // Aucune voie tant que le micro n'est pas prêt
    for (const valeur of entree[0] ?? []) {
      this.bloc[this.rempli++] = Math.max(-1, Math.min(1, valeur)) * 32767;
      if (this.rempli === TAILLE) {
        this.port.postMessage(this.bloc.buffer, [this.bloc.buffer]);
        this.bloc = new Int16Array(TAILLE);
        this.rempli = 0;
      }
    }
    return true;
  }
}

registerProcessor("micro", Micro);
