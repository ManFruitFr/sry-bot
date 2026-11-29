# sry bot — notifs TikTok + Twitch sur Discord (100 % gratuit)

Le bot tourne sur GitHub Actions toutes les ~10 min. Il poste sur Discord via un webhook nommé **SRY** :
- `new video just dropped 🎬` + lien, à chaque nouveau TikTok
- `sry is live 🔴` + titre, jeu et miniature, quand tu lances un live Twitch

Le 1er lancement mémorise ta dernière vidéo sans la poster (pas de spam).

## 1. Discord — webhook (2 min)
1. `#new-videos` → ⚙️ Modifier le salon → **Intégrations** → **Webhooks** → **Nouveau webhook**
2. Nom : `SRY` · Avatar : `sry-discord-icon.png`
3. **Copier l'URL du webhook** (garde-la secrète)
4. (Optionnel) refais pareil dans un salon `#live` pour séparer Twitch.

ID du rôle à pinger : Paramètres utilisateur → Avancés → **Mode développeur** ON,
puis Paramètres serveur → Rôles → clic droit sur `🔔 video ping` → **Copier l'identifiant**.

## 2. Twitch — appli développeur (3 min)
1. https://dev.twitch.tv/console (l'authentification à 2 facteurs doit être activée sur ton compte Twitch)
2. **Register Your Application** : nom `sry-bot`, OAuth Redirect `http://localhost`, catégorie `Other`, type **Confidential** → Create
3. **Manage** → copie le **Client ID**, puis **New Secret** → copie le **Client Secret**

## 3. GitHub (5 min)
1. Crée un compte sur github.com → **New repository** → nom `sry-bot` → **Public** (minutes gratuites illimitées ; tes secrets restent cachés)
2. **uploading an existing file** → glisse TOUT le contenu du dossier (y compris le dossier `.github`) → Commit
   - Si le dossier `.github` ne passe pas : **Add file → Create new file**, nom `.github/workflows/sry-bot.yml`, colle le contenu du fichier.
3. **Settings → Secrets and variables → Actions**
   - Onglet **Secrets** → New repository secret :
     | Nom | Valeur |
     |---|---|
     | `DISCORD_WEBHOOK_TIKTOK` | URL du webhook |
     | `DISCORD_WEBHOOK_TWITCH` | URL du webhook #live (optionnel, sinon même salon) |
     | `TWITCH_CLIENT_ID` | Client ID |
     | `TWITCH_CLIENT_SECRET` | Client Secret |
     | `PING_ROLE_ID` | ID du rôle (optionnel) |
   - Onglet **Variables** → New repository variable :
     | Nom | Valeur |
     |---|---|
     | `TIKTOK_USER` | ton @ TikTok (sans @) |
     | `TWITCH_USER` | ton pseudo Twitch |

## 4. Test
**Actions** → (active les workflows si demandé) → **sry bot** → **Run workflow** → coche **test** → Run.
Un message 🧪 doit arriver sur Discord. Si rouge ❌ : clique sur le run, copie les lignes `[sry]` et envoie-les à Claude.

C'est tout : ensuite ça tourne seul. GitHub peut décaler les passages de quelques minutes.

## Limites
- TikTok n'a pas d'API officielle gratuite : le bot passe par un service public (tikwm) puis par ta page profil en secours. Si TikTok change un truc, les logs afficheront `ERREUR`.
