// Prépare une image dans le navigateur, puis demande au serveur le code qu'elle contient.

// Plus grand, le modèle ne lit pas mieux et l'envoi dure plus longtemps
const COTE_MAX = 2048;
const QUALITE_JPEG = 0.92;

/** Réduit l'image et la convertit en JPEG, le format attendu par le serveur. */
async function preparer(fichier: File): Promise<Blob> {
  let image: ImageBitmap;
  try {
    // Le navigateur redresse aussi les photos prises avec un téléphone tourné
    image = await createImageBitmap(fichier);
  } catch {
    throw new Error("Ce fichier n'est pas une image lisible (JPEG, PNG ou WebP).");
  }
  const echelle = Math.min(1, COTE_MAX / Math.max(image.width, image.height));
  const toile = document.createElement("canvas");
  toile.width = Math.max(1, Math.round(image.width * echelle));
  toile.height = Math.max(1, Math.round(image.height * echelle));
  const dessin = toile.getContext("2d")!;
  // Le JPEG n'a pas de transparence : sans ce fond, elle deviendrait noire
  dessin.fillStyle = "white";
  dessin.fillRect(0, 0, toile.width, toile.height);
  dessin.imageSmoothingQuality = "high";
  dessin.drawImage(image, 0, 0, toile.width, toile.height);
  image.close();
  const jpeg = await new Promise<Blob | null>((resoudre) =>
    toile.toBlob(resoudre, "image/jpeg", QUALITE_JPEG),
  );
  if (!jpeg) throw new Error("L'image n'a pas pu être préparée.");
  return jpeg;
}

/** Rend le code lu dans l'image. En cas d'échec, l'erreur est lisible par l'étudiant. */
export async function lireCode(fichier: File): Promise<string> {
  const image = await preparer(fichier);
  let reponse: Response;
  try {
    reponse = await fetch("/api/image", {
      method: "POST",
      headers: { "Content-Type": "image/jpeg" },
      body: image,
    });
  } catch {
    throw new Error("Le serveur est injoignable.");
  }
  const contenu = await reponse.json().catch(() => null);
  if (!reponse.ok) {
    throw new Error(contenu?.detail ?? "Le serveur n'a pas pu lire l'image.");
  }
  return contenu.code;
}
