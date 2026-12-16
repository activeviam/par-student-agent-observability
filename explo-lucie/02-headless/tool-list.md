# Tools du AI chat d'Atoti UI

Inventaire des tools offerts au modèle par le chat, regroupés selon l'endroit où ils sont implémentés.

- La liste côté atoti-ui (sections 1 et 2) est complète.
- La liste côté serveur (section 3) ne l'est sans doute pas : le code serveur (repo `activepivot`) n'était pas accessible. Elle s'appuie sur les conversations enregistrées pour les tests et sur la doc publique.

## 1. Tools frontend (implémentés par atoti-ui, appelés via AG-UI)

Chaque tool est un `AITool` (`packages/ai-context/src/aiTools.types.ts`), enregistré avec `useRegisterAITools`.

### Application

Enregistrés par `application-shell` (`DangerousDashboardAITools.tsx`, `App.tsx`) et par `plugin-widget` (`WidgetPluginsContext.tsx`).

| Tool | Package | Rôle |
| --- | --- | --- |
| `getDashboardSchema` | `application-shell` | Renvoie le JSON Schema d'un dashboard. |
| `queryActiveDashboard` | `application-shell` | Lit les nœuds sélectionnés du dashboard actif, modifications non sauvegardées comprises. |
| `updateActiveDashboard` | `application-shell` | Applique un JSON Patch au dashboard actif, sans le sauvegarder. |
| `getSettings` | `settings` | Lit les paramètres de l'utilisateur. |
| `setSettings` | `settings` | Modifie les paramètres de l'utilisateur. |
| `getWidgetPlugins` | `plugin-widget` | Liste les types de widgets disponibles. |

### Dashboard

Enregistrés par `packages/dashboard/src/DangerousDashboardAITools.tsx` et `Dock.tsx`, et par `packages/widget/src/AWidget.tsx`.

| Tool | Package | Rôle |
| --- | --- | --- |
| `getFilters` | `dashboard` | Lit les filtres par portée : utilisateur, dashboard, page ou widget. |
| `setFilters` | `dashboard` | Définit les filtres d'une ou plusieurs portées. |
| `getQueryContext` | `dashboard` | Lit le contexte de requête par portée. |
| `setQueryContext` | `dashboard` | Définit le contexte de requête d'une ou plusieurs portées. |
| `addWidget` | `dashboard` | Ajoute un widget à une page, à côté d'un widget existant. |
| `renameWidget` | `dashboard` | Renomme un widget. |
| `addPage` | `dashboard-base` | Ajoute une page. |
| `removePage` | `dashboard-base` | Supprime une page. |
| `renamePage` | `dashboard-base` | Renomme une page. |
| `setActivePage` | `dashboard` | Change la page active. |
| `findFieldInDashboard` | `dashboard` | Trouve les widgets qui utilisent une mesure, une hiérarchie ou un niveau. |
| `displayAutoExplainResult` | `dashboard` | Affiche un résultat Auto-Explain dans une nouvelle page. |
| `getWidgetData` | `dashboard` | Renvoie les données d'un widget (CSV). |
| `getWidgetStatus` | `widget` | Indique si un widget fonctionne, charge encore ou est en erreur. |
| `getSelection` | `widget` | Renvoie la sélection de l'utilisateur dans un widget. |

### Par widget de dataviz

Définis dans `packages/data-visualization/src/useAIToolsForDataVisualizationWidgets.ts` et ajoutés à un widget par `withAIToolsForDataVisualizationWidgets`.

| Tool | Rôle |
| --- | --- |
| `getWidgetFields` | Lit le mapping des champs. |
| `setWidgetFields` | Définit le mapping des champs. |
| `getCube` | Lit le cube interrogé. |
| `setCube` | Change le cube interrogé. |
| `getFilters` | Lit les filtres du widget. |
| `setFilters` | Définit les filtres du widget. |
| `getQueryContext` | Lit le contexte de requête du widget. |
| `setQueryContext` | Définit le contexte de requête du widget. |
| `defineCalculatedMember` | Définit un membre calculé limité à la requête du widget. |
| `switchWidget` | Change le type du widget. |

- **Widgets concernés :** les pivot tables (v1 et v2), le tree table v1, le KPI et tous les graphiques Plotly.
- **Widgets non concernés :** table et table v2, tree table v2, drillthrough, database, quick filter et text editor.
- **Dans un dashboard,** `createDashboardTools` (`packages/dashboard-base/src/createDashboardTools.ts`) transforme ces tools : chacun prend un tableau `widgets` de `{ pageKey, leafKey }`. Les versions widget de `getFilters`, `setFilters`, `getQueryContext` et `setQueryContext` sont retirées au profit des versions dashboard.

## 2. Tools définis dans atoti-ui mais servis par le serveur

Le package `content-tools` (`packages/content-tools/src/contentTools.ts`) les déclare. Le Content Server les expose comme tools MCP.

| Tool | Rôle |
| --- | --- |
| `createDashboard` | Sauvegarde un nouveau dashboard. |
| `deleteDashboard` | Supprime un dashboard. |
| `getDashboardSchema` | Renvoie le JSON Schema d'un dashboard. |
| `getDashboardUrl` | Renvoie l'URL d'un dashboard. |
| `listDashboards` | Renvoie l'arborescence des dossiers et dashboards sous un dossier. |
| `moveDashboard` | Déplace un dashboard dans un autre dossier. |
| `queryDashboards` | Renvoie les dashboards qui correspondent à un filtre, et les nœuds sélectionnés. |
| `updateDashboard` | Applique un JSON Patch à un dashboard sauvegardé. |

## 3. Tools serveur (Atoti Intelligence)

### Tools observés

Ces noms viennent des conversations enregistrées dans `packages/ai-extension/src/visualize-this/__test_resources__/`.

| Catégorie | Tools |
| --- | --- |
| Découverte | `toolSearchTool`, `getCubeContext`, `getAvailableDimensions`, `getAvailableHierarchies`, `getAvailableLevels`, `getAvailableMeasureFolders`, `getAvailableMeasuresByFolder`, `getAvailableMembersFromLevelIdentifier`, `getAvailableContextValues`, `checkExistingLevel`, `checkExistingMemberInLevel` |
| MDX | `runMdxQuery` |
| Auto-Explain | `runAutoExplain`, `findAutoExplainResults` |
| Membres calculés et named sets | `createCalculatedMember`, `retrieveCalculatedMembers`, `retrieveCalculatedMeasures`, `retrieveNamedSets` |

## 4. Incohérences observées (audit du 2026-12-10, atoti 6.2.4)

Comparaison entre ce document et les tools réellement exposés par le serveur
(`GET /mcp` → 10 tools, cf. `benchmark/mcp_tools.json` ; runs AG-UI dans
`benchmark/results_*/`) :

| Ce document dit | Réalité observée | Source |
| --- | --- | --- |
| §3 Découverte : `getCubeContext`, `getAvailableDimensions/Hierarchies/Levels/MeasureFolders/...` | Absents de `/mcp` ; remplacés/consolidés par **`discoverCube`** | `mcp_tools.json` |
| §3 Auto-Explain : `runAutoExplain`, `findAutoExplainResults` uniquement | S'y ajoutent **`removeAutoExplainResult`** | `mcp_tools.json` |
| §3 Membres calculés : `createCalculatedMember`, `retrieveCalculatedMembers`, `retrieveCalculatedMeasures`, `retrieveNamedSets` | **`retrieveOneCalculatedMember`** exposé à la place ; les autres noms non vus sur `/mcp` (peut-être chat-only) | `mcp_tools.json` |
| §3 mentionne `toolSearchTool` (conversations enregistrées) | Toujours appelé côté chat dans les runs récents | `results_ui_agent/*/execution.json` |
| — (non documenté) | **`getConnectedServers`** nouveau côté chat | `REPORT_FINDINGS.md` |
| §2 : `createDashboard`, `deleteDashboard`, `moveDashboard`, `updateDashboard` exposés comme tools MCP | Présents sur `/mcp` mais **soumis à permissions** (`dashboard:create`, ...) ; exécutables via l'API Content REST (`/activeviam/content/rest/v8/files`) avec un user admin | `REPORT_FINDINGS.md` |
| §1 : `setWidgetFields` et autres tools dataviz | **Frontend-only** : ni sur `/mcp`, ni appelables en chat headless sans les passer dans le tableau `tools` du run | `REPORT_FINDINGS.md` |

Note : la liste réelle `/mcp` ne fait que **10 tools** ; la §3 ci-dessus repose
sur d'anciennes conversations enregistrées et n'est pas complète.
