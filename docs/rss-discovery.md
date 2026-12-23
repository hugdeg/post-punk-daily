# Collecte RSS sans IA — pilote

Huit médias du catalogue Sources existant : Post-Punk.com, Louder Than War, The Quietus,
Backseat Mafia, So Young, Music Feeds, The Big Takeover et UnderTheRadar. Les deux flux
connus sont configurés explicitement ; les autres sont recherchés uniquement via les
liens alternate RSS/Atom déclarés par leur éditeur. Une absence de flux ou un blocage
est signalé, pas contourné. HTTPS et redirections même hôte uniquement, sans secret,
sans cookie, requêtes bornées et quatre workers maximum.

Le workflow est manuel et déclenché une fois sur modification du code pilote. Aucun
cron ChatGPT ni nouvel appel IA. Il collecte les entrées récentes (14 jours), repère
des mots de genre, déduplique les liens, privilégie les signaux spécifiques et diversifie
les sources. Seuls titre, date, lien, source et signaux sont conservés dans le JSON
public 7 jours ; les corps d'articles ne sont pas publiés. Le rapprochement du titre
avec le catalogue public est un indice, pas une identification d'artiste. Le registre
privé de décisions n'est pas exporté et reste à consulter pour les exclusions.

Un flux vide, indisponible ou sans entrées pertinentes n'est pas une preuve d'absence
de nouveautés. Les groupes, dates d'activité, morceaux, photos, droits, vérifications
des sources primaires, équilibre des genres et dimanche patrimonial nécessitent une
phase éditoriale. Aucun artiste n'est publié ou ajouté à Supabase par cette collecte.

Consulter Actions → Collecte musicale RSS sans IA → dernier run → résumé / artefact
ppd-rss-discoveries. Après recette réelle, planifier une collecte quotidienne indépendante
et rapprocher les pistes du registre privé avant sélection par IA. Ne pas réactiver les
automatisations ChatGPT en pause.
