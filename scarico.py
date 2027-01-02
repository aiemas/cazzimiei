import requests
import json
import os
import time
from pathlib import Path


# ============================================================
# CONFIGURAZIONE
# ============================================================

URL = "https://vixsrc.to/api/list/movie/?lang=it"
URL_TV = "https://vixsrc.to/api/list/tv/?lang=it"

OUTPUT_LISTONE = "listone.json"
OUTPUT_LISTONE_TV = "listone_tv.json"

OUTPUT_VOD = "vod.json"
OUTPUT_TV = "tv.json"
CARTELLA_EPISODI = Path("episodi")

TMDB_API_URL = "https://api.themoviedb.org/3/movie"
TMDB_TV_API_URL = "https://api.themoviedb.org/3/tv"
# ============================================================
# RECUPERA DETTAGLI EPISODI DA TMDB
# ============================================================

def scarica_episodi_stagione(api_key, tmdb_id, numero_stagione):

    url = f"{TMDB_TV_API_URL}/{tmdb_id}/season/{numero_stagione}"

    response = requests.get(
        url,
        params={
            "api_key": api_key,
            "language": "it-IT"
        },
        timeout=30,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    if response.status_code == 404:
        return []

    response.raise_for_status()

    dati = response.json()

    episodi = []

    for episodio in dati.get("episodes", []):

        still_path = episodio.get("still_path")

        episodi.append({
            "episode_number": episodio.get("episode_number"),
            "title": episodio.get("name"),
            "overview": episodio.get("overview"),
            "thumbnail": (
                f"https://image.tmdb.org/t/p/w500{still_path}"
                if still_path else None
            ),
            "runtime": episodio.get("runtime")
        })

    return episodi

# ============================================================
# GESTIONE FILE SEPARATI DEGLI EPISODI
# ============================================================

def percorso_file_episodi(tmdb_id):
    return CARTELLA_EPISODI / f"{tmdb_id}.json"


def carica_dettagli_episodi(tmdb_id):

    percorso = percorso_file_episodi(tmdb_id)

    if not percorso.exists():
        return {}

    try:
        dati = json.loads(
            percorso.read_text(encoding="utf-8")
        )

        return dati if isinstance(dati, dict) else {}

    except Exception as errore:
        print(
            f"Errore lettura episodi serie {tmdb_id}: {errore}"
        )
        return {}


def salva_dettagli_episodi(tmdb_id, dettagli):

    CARTELLA_EPISODI.mkdir(
        parents=True,
        exist_ok=True
    )

    percorso = percorso_file_episodi(tmdb_id)

    percorso.write_text(
        json.dumps(
            dettagli,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )


# ============================================================
# SCARICA LISTA VIX
# ============================================================

def scarica_listone():

    print(f"Scarico: {URL}")

    response = requests.get(
        URL,
        timeout=60,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    response.raise_for_status()

    print(f"HTTP: {response.status_code}")
    print(f"Dimensione risposta: {len(response.content)} byte")

    data = response.json()

    Path(OUTPUT_LISTONE).write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"Creato: {OUTPUT_LISTONE}")

    return data

def scarica_listone_tv():

    print(f"Scarico: {URL_TV}")

    response = requests.get(
        URL_TV,
        timeout=60,
        headers={
            "User-Agent": "Mozilla/5.0"
        }
    )

    response.raise_for_status()

    print(f"HTTP: {response.status_code}")
    print(f"Dimensione risposta: {len(response.content)} byte")

    data = response.json()

    Path(OUTPUT_LISTONE_TV).write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"Creato: {OUTPUT_LISTONE_TV}")

    return data


# ============================================================
# CREA / AGGIORNA VOD.JSON
# ============================================================

def crea_vod(data):

    api_key = os.environ.get("TMDB_API_KEY")

    if not api_key:
        raise RuntimeError(
            "TMDB_API_KEY non trovata nelle variabili d'ambiente"
        )

    # --------------------------------------------------------
    # Carica vod.json esistente, se presente
    # --------------------------------------------------------

    percorso_vod = Path(OUTPUT_VOD)

    if percorso_vod.exists():

        print()
        print(f"Carico {OUTPUT_VOD} esistente...")

        try:
            film = json.loads(
                percorso_vod.read_text(
                    encoding="utf-8"
                )
            )

            if not isinstance(film, list):
                print("vod.json non contiene una lista. Lo ricreo.")
                film = []

        except Exception as errore:

            print(
                f"Errore nella lettura di {OUTPUT_VOD}: {errore}"
            )

            film = []

    else:

        print()
        print(
            f"{OUTPUT_VOD} non esiste. "
            "Verrà creato da zero."
        )

        film = []

    # --------------------------------------------------------
    # Crea indice degli ID già presenti
    # --------------------------------------------------------

    ids_esistenti = {
        elemento.get("tmdb_id")
        for elemento in film
        if elemento.get("tmdb_id")
    }

    # --------------------------------------------------------
    # Trova solamente i nuovi film
    # --------------------------------------------------------

    nuovi_film = []

    for elemento in data:

        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        if tmdb_id not in ids_esistenti:
            nuovi_film.append(elemento)

    print()
    print(f"Film presenti in listone Vix: {len(data)}")
    print(f"Film già presenti in vod.json: {len(ids_esistenti)}")
    print(f"Nuovi film da scaricare: {len(nuovi_film)}")
    print()

    # --------------------------------------------------------
    # Se non ci sono nuovi film, non interroga TMDB
    # --------------------------------------------------------

    if not nuovi_film:
        print("Nessun nuovo film.")

    # --------------------------------------------------------
    # Aggiorna PEGI dei film già presenti
    # --------------------------------------------------------

    film_da_aggiornare = [
        elemento
        for elemento in film
        if "pegi" not in elemento
    ]

    print(
        f"Film senza PEGI da aggiornare: "
        f"{len(film_da_aggiornare)}"
    )

    for indice, elemento in enumerate(
        film_da_aggiornare,
        start=1
    ):
        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        print(
            f"[PEGI FILM {indice}/{len(film_da_aggiornare)}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:
            response = requests.get(
                f"{TMDB_API_URL}/{tmdb_id}/release_dates",
                params={
                    "api_key": api_key
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            response.raise_for_status()

            dati_release = response.json()

            pegi = ""

            for paese in dati_release.get("results", []):
                if paese.get("iso_3166_1") == "IT":
                    for release in paese.get(
                        "release_dates",
                        []
                    ):
                        certificazione = release.get(
                            "certification"
                        )

                        if certificazione:
                            pegi = certificazione
                            break

                    break

            elemento["pegi"] = pegi

            print(
                f"    PEGI: {pegi or 'non disponibile'}"
            )

        except Exception as errore:
            print(
                f"    ERRORE PEGI FILM {tmdb_id}: "
                f"{errore}"
            )

        time.sleep(0.1)

    percorso_vod.write_text(
        json.dumps(
            film,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print("PEGI film aggiornati.")
    print()
    print("PEGI film aggiornati.")

    # --------------------------------------------------------
    # Aggiorna RUNTIME dei film già presenti
    # --------------------------------------------------------
    film_da_aggiornare_runtime = [
        elemento
        for elemento in film
        if "runtime" not in elemento
    ]

    print(
        f"Film senza durata da aggiornare: "
        f"{len(film_da_aggiornare_runtime)}"
    )

    for indice, elemento in enumerate(
        film_da_aggiornare_runtime,
        start=1
    ):
        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        print(
            f"[RUNTIME FILM {indice}/{len(film_da_aggiornare_runtime)}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:
            response = requests.get(
                f"{TMDB_API_URL}/{tmdb_id}",
                params={
                    "api_key": api_key
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            response.raise_for_status()

            dati = response.json()

            elemento["runtime"] = dati.get("runtime")

            print(
                f"    Durata: "
                f"{dati.get('runtime') or 'non disponibile'} minuti"
            )

        except Exception as errore:
            print(
                f"    ERRORE RUNTIME FILM {tmdb_id}: "
                f"{errore}"
            )

        time.sleep(0.1)

    percorso_vod.write_text(
        json.dumps(
            film,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print("Durate film aggiornate.")

    # --------------------------------------------------------
    # Scarica da TMDB solamente i nuovi film
    # --------------------------------------------------------

    print("Inizio recupero dati TMDB per i nuovi film...")
    print()

    totale_nuovi = len(nuovi_film)

    for indice, elemento in enumerate(nuovi_film, start=1):

        tmdb_id = elemento.get("tmdb_id")
        imdb_id = elemento.get("imdb_id")

        print(
            f"[{indice}/{totale_nuovi}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:

            response = requests.get(
                f"{TMDB_API_URL}/{tmdb_id}",
                params={
                    "api_key": api_key,
                    "language": "it-IT",
                    "append_to_response": "release_dates"
                },
                timeout=30,
                headers={
                   "User-Agent": "Mozilla/5.0"
                }
            )

            if response.status_code == 404:

                print(
                    f"    Film non trovato su TMDB: {tmdb_id}"
                )

                continue

            response.raise_for_status()

            dati = response.json()

            # Certificazione italiana
            pegi = ""

            release_dates = dati.get("release_dates", {}).get("results", [])

            for paese in release_dates:
                if paese.get("iso_3166_1") == "IT":
                    for release in paese.get("release_dates", []):
                        certificazione = release.get("certification")
                        if certificazione:
                            pegi = certificazione
                            break
                    break

            film.append({
                "tmdb_id": tmdb_id,
                "imdb_id": imdb_id,
                "recent_until": int(time.time() * 1000) + (48 * 60 * 60 * 1000),
                "pegi": pegi,
                "runtime": dati.get("runtime"),
                "title": dati.get("title"),
                "original_title": dati.get("original_title"),
                "year": (
                    dati.get("release_date", "")[:4]
                    if dati.get("release_date")
                    else None
                ),
                "poster": (
                    f"https://image.tmdb.org/t/p/w500"
                    f"{dati['poster_path']}"
                    if dati.get("poster_path")
                    else None
                ),
                "backdrop": (
                    f"https://image.tmdb.org/t/p/w1280"
                    f"{dati['backdrop_path']}"
                    if dati.get("backdrop_path")
                    else None
                ),
                "rating": dati.get("vote_average"),
                "overview": dati.get("overview"),
                "genres": [
                    genere.get("name")
                    for genere in dati.get("genres", [])
                ]
            })

            print(
                f"    OK: {dati.get('title')}"
            )

        except Exception as errore:

            print(
                f"    ERRORE TMDB {tmdb_id}: {errore}"
            )

        time.sleep(0.1)

        # --------------------------------------------------------
    # Porta tutti i nuovi film in cima
    # mantenendo il loro ordine originale
    # --------------------------------------------------------

    nuovi_ids = {
        elemento.get("tmdb_id")
        for elemento in nuovi_film
    }

    nuovi_aggiunti = [
        elemento
        for elemento in film
        if elemento.get("tmdb_id") in nuovi_ids
    ]

    vecchi_film = [
        elemento
        for elemento in film
        if elemento.get("tmdb_id") not in nuovi_ids
    ]

    film = nuovi_aggiunti + vecchi_film

    # --------------------------------------------------------
    # Salva vod.json aggiornato
    # --------------------------------------------------------

    percorso_vod.write_text(
        json.dumps(
            film,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print(
        f"Aggiornato {OUTPUT_VOD} "
        f"con {len(film)} film totali."
    )

# ============================================================
# CREA / AGGIORNA TV.JSON
# ============================================================

def crea_tv(data):

    api_key = os.environ.get("TMDB_API_KEY")

    if not api_key:
        raise RuntimeError(
            "TMDB_API_KEY non trovata nelle variabili d'ambiente"
        )

    # --------------------------------------------------------
    # Carica tv.json esistente, se presente
    # --------------------------------------------------------

    percorso_tv = Path(OUTPUT_TV)

    if percorso_tv.exists():

        print()
        print(f"Carico {OUTPUT_TV} esistente...")

        try:
            serie = json.loads(
                percorso_tv.read_text(
                    encoding="utf-8"
                )
            )

            if not isinstance(serie, list):
                print("tv.json non contiene una lista. Lo ricreo.")
                serie = []

        except Exception as errore:

            print(
                f"Errore nella lettura di {OUTPUT_TV}: {errore}"
            )

            serie = []

    else:

        print()
        print(
            f"{OUTPUT_TV} non esiste. "
            "Verrà creato da zero."
        )

        serie = []

    # --------------------------------------------------------
    # Crea indice degli ID già presenti
    # --------------------------------------------------------

    ids_esistenti = {
        elemento.get("tmdb_id")
        for elemento in serie
        if elemento.get("tmdb_id")
    }

    # --------------------------------------------------------
    # Trova solamente le nuove serie
    # --------------------------------------------------------

    nuove_serie = []

    for elemento in data:

        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        if tmdb_id not in ids_esistenti:
            nuove_serie.append(elemento)

    print()
    print(f"Serie presenti in listone TV Vix: {len(data)}")
    print(f"Serie già presenti in tv.json: {len(ids_esistenti)}")
    print(f"Nuove serie da scaricare: {len(nuove_serie)}")
    print()

    # --------------------------------------------------------
    # Se non ci sono nuove serie, non interroga TMDB
    # --------------------------------------------------------

    if not nuove_serie:
        print("Nessuna nuova serie.")

        # --------------------------------------------------------
    # Aggiorna PEGI delle serie già presenti
    # --------------------------------------------------------

    serie_da_aggiornare = [
        elemento
        for elemento in serie
        if "pegi" not in elemento
    ]

    print(
        f"Serie senza PEGI da aggiornare: "
        f"{len(serie_da_aggiornare)}"
    )

    for indice, elemento in enumerate(
        serie_da_aggiornare,
        start=1
    ):

        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        print(
            f"[PEGI TV {indice}/{len(serie_da_aggiornare)}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:

            response = requests.get(
                f"{TMDB_TV_API_URL}/{tmdb_id}/content_ratings",
                params={
                    "api_key": api_key
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            response.raise_for_status()

            dati_rating = response.json()

            pegi = ""

            for paese in dati_rating.get("results", []):

                if paese.get("iso_3166_1") == "IT":

                    rating = paese.get("rating")

                    if rating:
                        pegi = rating

                    break

            elemento["pegi"] = pegi

            print(
                f"    PEGI: {pegi or 'non disponibile'}"
            )

        except Exception as errore:

            print(
                f"    ERRORE PEGI TV {tmdb_id}: {errore}"
            )

        time.sleep(0.1)

    # --------------------------------------------------------
    # Salva tv.json dopo l'aggiornamento PEGI
    # --------------------------------------------------------

    percorso_tv.write_text(
        json.dumps(
            serie,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print("PEGI serie TV aggiornati.")
    print()
    
        # --------------------------------------------------------
    # Aggiorna RUNTIME di tutte le serie già presenti
    # --------------------------------------------------------
    serie_da_aggiornare_runtime = [
        elemento
        for elemento in serie
        if "runtime" not in elemento
    ]

    print(
        f"Serie senza durata da aggiornare: "
        f"{len(serie_da_aggiornare_runtime)}"
    )

    for indice, elemento in enumerate(
        serie_da_aggiornare_runtime,
        start=1
    ):
        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        print(
            f"[RUNTIME TV {indice}/{len(serie_da_aggiornare_runtime)}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:
            response = requests.get(
                f"{TMDB_TV_API_URL}/{tmdb_id}",
                params={
                    "api_key": api_key
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            response.raise_for_status()

            dati = response.json()

            runtime_list = dati.get("episode_run_time") or []
            runtime = runtime_list[0] if runtime_list else None

            elemento["runtime"] = runtime

            print(
                f"    Durata episodio: "
                f"{runtime if runtime else 'non disponibile'} minuti"
            )

        except Exception as errore:
            print(
                f"    ERRORE RUNTIME TV {tmdb_id}: "
                f"{errore}"
            )

        time.sleep(0.1)

    # Salva tv.json dopo l'aggiornamento del runtime
    percorso_tv.write_text(
        json.dumps(
            serie,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print("Durate serie TV aggiornate.")
    print()

    # --------------------------------------------------------
    # Scarica da TMDB solamente le nuove serie
    # --------------------------------------------------------

    print("Inizio recupero dati TMDB per le nuove serie...")
    print()

    totale_nuove = len(nuove_serie)

    for indice, elemento in enumerate(nuove_serie, start=1):

        tmdb_id = elemento.get("tmdb_id")
        imdb_id = elemento.get("imdb_id")

        print(
            f"[{indice}/{totale_nuove}] "
            f"TMDB ID: {tmdb_id}"
        )

        try:

            response = requests.get(
                f"{TMDB_TV_API_URL}/{tmdb_id}",
                params={
                    "api_key": api_key,
                    "language": "it-IT",
                    "append_to_response": "content_ratings"
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }


            )

            if response.status_code == 404:

                print(
                    f"    Serie non trovata su TMDB: {tmdb_id}"
                )

                continue

            response.raise_for_status()

            dati = response.json()
            runtime_list = dati.get("episode_run_time") or []
            runtime = runtime_list[0] if runtime_list else None

            pegi = ""

            for paese in dati.get("content_ratings", {}).get("results", []):

                if paese.get("iso_3166_1") == "IT":

                    rating = paese.get("rating")

                    if rating:
                        pegi = rating

                    break

            stagioni = []

            for stagione in dati.get("seasons", []):

                numero_stagione = stagione.get(
                    "season_number"
                )

                numero_episodi = stagione.get(
                    "episode_count"
                )

                if numero_stagione is None:
                    continue

                stagioni.append({
                    "season": numero_stagione,
                    "episodes": numero_episodi or 0
                })

            serie.append({
                "tmdb_id": tmdb_id,
                "imdb_id": imdb_id,
                "recent_until": int(time.time() * 1000) + (48 * 60 * 60 * 1000),
                "type": "tv",
                "title": dati.get("name"),
                "original_title": dati.get("original_name"),
                "year": (
                    dati.get("first_air_date", "")[:4]
                    if dati.get("first_air_date")
                    else None
                ),
                "poster": (
                    f"https://image.tmdb.org/t/p/w500"
                    f"{dati['poster_path']}"
                    if dati.get("poster_path")
                    else None
                ),
                "backdrop": (
                    f"https://image.tmdb.org/t/p/w1280"
                    f"{dati['backdrop_path']}"
                    if dati.get("backdrop_path")
                    else None
                ),
                "rating": dati.get("vote_average"),
                "pegi": pegi,
                "runtime": runtime,
                "overview": dati.get("overview"),
                "genres": [
                    genere.get("name")
                    for genere in dati.get("genres", [])
                ],
                "seasons": stagioni
            })

            print(
                f"    OK: {dati.get('name')} "
                f"({len(stagioni)} stagioni)"
            )

        except Exception as errore:

            print(
                f"    ERRORE TMDB {tmdb_id}: {errore}"
            )

        time.sleep(0.1)

    # --------------------------------------------------------
    # Porta tutte le nuove serie in cima
    # mantenendo il loro ordine originale
    # --------------------------------------------------------

    nuovi_ids = {
        elemento.get("tmdb_id")
        for elemento in nuove_serie
    }

    nuove_aggiunte = [
        elemento
        for elemento in serie
        if elemento.get("tmdb_id") in nuovi_ids
    ]

    vecchie_serie = [
        elemento
        for elemento in serie
        if elemento.get("tmdb_id") not in nuovi_ids
    ]

    serie = nuove_aggiunte + vecchie_serie

    
    
    # --------------------------------------------------------
    # MIGRA EPISODI E AGGIORNA I FILE SEPARATI
    # --------------------------------------------------------

    print()
    print("Migrazione e aggiornamento episodi...")
    print()

    CARTELLA_EPISODI.mkdir(
        parents=True,
        exist_ok=True
    )

    # --------------------------------------------------------
    # FASE 1: SPOSTA I DETTAGLI GIÀ PRESENTI
    # DA TV.JSON AI FILE SEPARATI
    # --------------------------------------------------------

    print("Migrazione dei dettagli già scaricati...")

    for elemento in serie:

        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        dettagli_vecchi = elemento.pop(
            "episodes_details",
            {}
        )

        if not isinstance(dettagli_vecchi, dict):
            dettagli_vecchi = {}

        dettagli_file = carica_dettagli_episodi(tmdb_id)

        # Conserva i dati migliori se esistono in entrambe
        # le posizioni
        for stagione, episodi in dettagli_vecchi.items():

            episodi_file = dettagli_file.get(stagione, [])

            if not isinstance(episodi_file, list):
                episodi_file = []

            if not isinstance(episodi, list):
                continue

            if len(episodi) > len(episodi_file):
                dettagli_file[stagione] = episodi

        if dettagli_file:
            salva_dettagli_episodi(
                tmdb_id,
                dettagli_file
            )

    # Salva subito tv.json senza i dettagli degli episodi
    percorso_tv.write_text(
        json.dumps(
            serie,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print("Migrazione completata.")
    print()

    # --------------------------------------------------------
    # FASE 2: CONTROLLA LE STAGIONI E SCARICA SOLO
    # QUELLE NUOVE O INCOMPLETE
    # --------------------------------------------------------

    print("Controllo stagioni e miniature...")
    print()

    for indice, elemento in enumerate(serie, start=1):

        tmdb_id = elemento.get("tmdb_id")

        if not tmdb_id:
            continue

        print(
            f"[STAGIONI TV {indice}/{len(serie)}] "
            f"{elemento.get('title', tmdb_id)}"
        )

        dettagli_esistenti = carica_dettagli_episodi(
            tmdb_id
        )

        try:

            response = requests.get(
                f"{TMDB_TV_API_URL}/{tmdb_id}",
                params={
                    "api_key": api_key,
                    "language": "it-IT"
                },
                timeout=30,
                headers={
                    "User-Agent": "Mozilla/5.0"
                }
            )

            response.raise_for_status()
            dati_serie = response.json()

            stagioni_aggiornate = []

            for stagione in dati_serie.get("seasons", []):

                numero = stagione.get("season_number")
                episodi_attesi = stagione.get("episode_count") or 0

                if numero is None or numero == 0:
                    continue

                stagioni_aggiornate.append({
                    "season": numero,
                    "episodes": episodi_attesi
                })

            elemento["seasons"] = stagioni_aggiornate

            for stagione in stagioni_aggiornate:

                numero = stagione["season"]
                episodi_attesi = stagione["episodes"]

                # Salta speciali e stagioni vuote
                if numero == 0 or episodi_attesi <= 0:
                    continue

                chiave_stagione = str(numero)

                episodi_esistenti = dettagli_esistenti.get(
                    chiave_stagione,
                    []
                )

                # Salta le stagioni già complete
                if (
                    isinstance(episodi_esistenti, list)
                    and len(episodi_esistenti) == episodi_attesi
                ):
                    continue

                print(
                    f"    Scarico stagione {numero} "
                    f"({episodi_attesi} episodi)..."
                )

                try:

                    episodi = scarica_episodi_stagione(
                        api_key,
                        tmdb_id,
                        numero
                    )

                    if len(episodi) >= len(episodi_esistenti):
                        dettagli_esistenti[chiave_stagione] = episodi

                    # Salva subito la stagione nel suo file
                    salva_dettagli_episodi(
                        tmdb_id,
                        dettagli_esistenti
                    )

                    print(
                        f"    Recuperati {len(episodi)} "
                        f"episodi su {episodi_attesi}"
                    )

                except Exception as errore:

                    print(
                        f"    ERRORE stagione {numero}: {errore}"
                    )

                time.sleep(0.2)

            # Salva anche eventuali dettagli già presenti
            salva_dettagli_episodi(
                tmdb_id,
                dettagli_esistenti
            )

        except Exception as errore:

            print(
                f"    ERRORE aggiornamento serie {tmdb_id}: "
                f"{errore}"
            )

        time.sleep(0.2)

    print()
    print("Controllo episodi e miniature completato.")
    print()

    print()


    # --------------------------------------------------------
    # Salva tv.json aggiornato
    # --------------------------------------------------------

    percorso_tv.write_text(
        json.dumps(
            serie,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print()
    print(
        f"Aggiornato {OUTPUT_TV} "
        f"con {len(serie)} serie totali."
    )


# ============================================================
# MAIN
# ============================================================

def main():

    data = scarica_listone()
    data_tv = scarica_listone_tv()

    crea_vod(data)
    crea_tv(data_tv)


if __name__ == "__main__":
    main()
