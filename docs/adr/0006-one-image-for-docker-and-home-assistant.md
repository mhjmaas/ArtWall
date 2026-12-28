# One image for Docker and Home Assistant

> **Status:** Accepted, for ticket #68.

One image runs by itself in Docker, and as a Home Assistant app. The environment tells them apart: `home_assistant/config.yaml` sets `INGRESS_GATEWAY` and `APP_OPTIONS`, and without them Artwall is standalone.

## Behind Home Assistant's gateway

Home Assistant logs the user in and passes requests on from `172.30.32.2`, with the path that it serves Artwall under in `X-Ingress-Path`. `shell/gateway.py` refuses every other address, apart from the container's own health check, and believes the header only from the gateway and only in the form of an ingress path. The server writes that prefix in the page, and `frontend/src/lib/navigation/prefix.ts` is the one place that adds it.

The direct port that a user can switch on is another port, so the rule for the first one stays as it is. It needs the option as well as a port number, because without the option any other app could reach a port that listens, also when it is not open to the network.

## How addresses carry an Artwork ID

Home Assistant decodes the path of an address twice, so a name with `#`, `?`, or `%20` arrives as something else. It also refuses addresses that look like an attack, and `Concatenation (1962)` does. Names of saved searches can be like that, and so can Artwork IDs from before ticket #69, which have a path. So an address carries an ID, or the name of a saved search, as `~` with its UTF-8 bytes in base64url (`core/addresses.py` and `lib/navigation/addressText.ts`). The Artwork ID itself is as ADR-0001 has it, and a plain one in an address works too, as does an older one with its path.

The query of a request, with what a user searches for and filters on, travels packed in the same way as `?packed=~…`, but only behind Home Assistant. `requestAddress` packs it and `shell/gateway.py` unpacks it.

## The address in the browser

Home Assistant shows an app in a frame, and the browser shows the address of the page around it. `lib/navigation/homeAssistantFrame.ts` has that page show where Artwall is, so that reloads and shared links work. Home Assistant passes on only the path, so the filters are a part of it there. It uses the messages `home-assistant/subscribe-properties` and `home-assistant/navigate`, which are in Home Assistant's source and not in its documentation. If they stop working, Artwall still opens, at the wall.

The page around it is `100vh` high, which in Safari on an iPad is more than the screen shows while the toolbar is there. So `lib/homeAssistantHeight.ts` sets the height of that page to `100dvh` while Artwall is open, and takes that away when the frame goes. This works because Home Assistant serves both from one address.

Home Assistant also keeps the frame clear of the edges of the screen, such as the bar at the bottom of an iPhone or an iPad, with an empty bar in its own color. Artwall keeps clear of them itself, so it asks for the whole room with `handleSafeArea` in `home-assistant/subscribe-properties`. Home Assistant then tells how much to keep clear, and `lib/homeAssistantInsets.ts` puts that in `--safe-top`, `--safe-right`, `--safe-bottom`, and `--safe-left`, which are the browser's own `env()` everywhere else. The frame still keeps clear of the top, because Artwall's pages do not.

A new Artwall starts in the language of Home Assistant, which `features/language/homeAssistantLanguage.ts` reads as `hass.config.language` on the `<home-assistant>` element of the page around it. That is not in Home Assistant's documentation either. It was there at once in Chromium and in the app on an iPhone, with Home Assistant 2026.12.3. The `lang` of that page is no good for it, because that is the language of the person who looks. Home Assistant's API tells the language too, but only to an app that may do everything that an administrator may. Artwall does not ask for that: the first-time setup asks the user anyway, so a wrong start costs one press. When the language cannot be read, that of the browser counts, and nothing is logged.

Leaving through the sidebar removes the frame without a question. So unsaved edits are kept in the browser, and offered when the form opens again (`features/edit/drafts/drafts.ts`). A picture that is being added is kept in the same way, with its crop, its details, and its folder (`features/adding/leaving/keptPicture.ts`). The picture itself stays on the server. The place on the wall is kept there too (`lib/navigation/keptPlace.ts`), because the history of the frame goes with it.

## Considered options

- Two images, one from Home Assistant's base image: twice the work for each release, and that base is Alpine, where `watchdog` has to be built.
- Relative addresses in the frontend, without a prefix from the server: they break on `/artwork/…`, which is one level deeper than the wall.
- Only the Artwork ID as it is, because a hash needs no encoding: older links have a path, and saved searches a name.
