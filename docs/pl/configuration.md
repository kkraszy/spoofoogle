# Konfiguracja

Zacznij od [kreatora pierwszej konfiguracji](first-run.md). Kreator i zwykłe zakładki używają tej samej zapisanej konfiguracji. **Konfiguracja początkowa** jest na górnej belce; ponowne przejście zachowuje dane logowania, pokoje i OAuth urządzeń oraz wymaga nowych potwierdzeń odpowiedzi głosowych.

## Sekcje panelu i zakres ustawień

| Miejsce | Ustawienia i zakres |
| --- | --- |
| **Asystent AI → Połączenia** | Dostawca i model AI dla całego domu, saldo/limity konta i wspólne połączenie HA MCP |
| **Asystent AI → Odpowiedzi** | Effort, styl odpowiedzi, jednostki i czas: wspólne lub osobne dla urządzenia |
| **Asystent AI → Kontekst** | Tożsamość asystenta, widoczny podgląd instrukcji, fakty domu i dodatkowy kontekst głośnika |
| **Mowa i pokoje → Głos** | Whisper, Piper, języki rozpoznawania/odpowiedzi i nasłuch: domyślne lub dla urządzenia |
| **Mowa i pokoje → Komendy** | Frazy lokalne, jednostki czasu, liczebniki i aliasy muzyki: domyślne lub dla urządzenia |
| **Mowa i pokoje → Pokoje** | Wspólne pokoje lokalne, nazwy głośników i jawne mapowania HA |
| **Ustawienia** | Sieć, wspólny wybór odpowiadającego głośnika, lokalne HA i retencja transkrypcji |
| **Timery / Diagnostyka** | Zdarzenia wszystkich głośników lub wybranego urządzenia |

Etykiety określają ustawienia wspólne, domyślne i nadpisania urządzenia. Selektor głośnika jest ukryty w globalnych połączeniach i pokojach. Odświeżanie w tle aktualizuje dane, zachowując edycję, rozwinięte szczegóły, fokus i zaznaczony tekst. Panel ma jeden ciemny motyw. PL/EN jest preferencją przeglądarki, niezależną od języka mowy.

## Połączenia AI i modele

W **Asystent AI → Połączenia** wybierz **Codex CLI**, **OpenAI API** lub **DeepSeek API**, tam wybierz model i zapisz. Ten wybór dotyczy wszystkich głośników; rozmowy i kontekst pozostają osobne. Sama zmiana selektora nie aktywuje niezapisanego wyboru.

| Dostawca | Konfiguracja | Informacje o koncie |
| --- | --- | --- |
| Codex CLI, domyślny po instalacji | Zaloguj własne obsługiwane konto ChatGPT i odśwież listę dostępnych modeli | Okna limitów, terminy odnowienia i dzienne dane tokenów, jeśli obsługuje je zainstalowany CLI |
| OpenAI API, eksperymentalny | Wpisz klucz OpenAI API, odśwież modele, wybierz model i zapisz | Link do rozliczeń OpenAI; zwykły klucz projektu nie udostępnia tu salda kredytów |
| DeepSeek API, eksperymentalny | Wpisz osobny klucz DeepSeek, odśwież modele, wybierz model i zapisz | Saldo i waluta zwrócone przez DeepSeek |

Codex korzysta z istniejącego CLI lub przypiętej oficjalnej paczki instalatora po sprawdzeniu SHA-256. **Domyślny model Codexa** korzysta z konfiguracji CLI. Zapis wspólnego modelu ma pierwszeństwo przed dawnymi ustawieniami modelu poszczególnych głośników; aktualizacja zachowuje stare wybory do zapisania wspólnego modelu. Przegląd odczytuje rzeczywistą konfigurację.

OpenAI i DeepSeek zachowują osobne klucze i wybory modeli. Puste pole klucza zachowuje zapisany klucz; przeglądarka nie otrzymuje jego wartości. **Usuń klucz API** usuwa tylko lokalnie zapisany klucz danego dostawcy, zachowując backend i model. Bez zapisanego klucza przycisk jest nieaktywny. Po usunięciu klucza aktywnego API dodaj nowy lub samodzielnie wybierz inny backend. Klucz ze środowiska zmienia się na serwerze. Usunięcie go z panelu nie unieważnia klucza u dostawcy.

Lista modeli i test dostępu korzystają z wybranego dostawcy/klucza. Udany test potwierdza dostęp do modelu i opcjonalnie narzędzi MCP, a nie środki ani słyszalną odpowiedź. **Połączono** odzwierciedla ostatni test albo logowanie Codexa; znany błąd API jest pokazywany osobno. Samo logowanie Codexa nie jest testem odpowiedzi. API jest rozliczane oddzielnie od ChatGPT. Wykonaj próbę głosową na własnym urządzeniu; testy adapterów nie potwierdzają zgodności fizycznych głośników z backendami API.

### Parametry odpowiedzi

Effort i styl pozostają w **Odpowiedziach**, z wartościami domyślnymi lub nadpisaniem głośnika. OpenAI używa wybranego effortu. DeepSeek mapuje Niski na wyłączenie rozumowania (`none`), Średni na `low`, Wysoki na `high`. Wyższy effort może zwiększyć opóźnienie. Obsługiwane lokalne komendy HA/timerów są wykonywane przed AI; nieudane lub niepotwierdzone akcje domowe nie są automatycznie powtarzane ani przenoszone do innego dostawcy.

## DeepSeek API

Utwórz własny klucz w [DeepSeek Platform](https://platform.deepseek.com/), wybierz **DeepSeek API**, odśwież modele i zapisz. Początkowy model to `deepseek-flash`; dostępność dla konta sprawdzaj przez zwróconą listę. Adapter używa [Responses API](https://api-docs.deepseek.com/guides/responses_api/) pod `https://api.deepseek.com`, z lokalnym wykonywaniem narzędzi HA MCP. Wyszukiwanie WWW DeepSeek nie jest włączone w tej integracji. Opcja wyszukiwania OpenAI dotyczy tylko OpenAI.

## Saldo, limity i błędy API

Przycisk **Odśwież saldo / limity** odczytuje zapisane konto wybranego dostawcy, z cache 60 sekund. Nie wysyła pytania AI ani akcji HA i nie korzysta z niezapisanego szkicu klucza.

- **DeepSeek:** dostępne saldo, waluta i informacja o dostępności środków. Ten endpoint nie zwraca kosztów dziennych ani tygodniowych.
- **Codex CLI:** rzeczywiste długości okien limitów i terminy odnowienia, zwykle pięć godzin i tydzień. Krótsze okno nie jest nazywane limitem dziennym. Gdy CLI to obsługuje, panel pokazuje tokeny dziś i z ostatnich siedmiu dni, według UTC. Dane obejmują inne sesje tego samego konta. Starszy CLI może udostępniać limity bez statystyk tokenów.
- **OpenAI:** link do panelu rozliczeń. Organizacyjne Costs/Usage wymaga osobnego klucza administracyjnego; Spoofoogle o niego nie prosi i nie zapisuje go do tej funkcji.

Aktywność i Diagnostyka rozróżniają **Brak środków API**, **Limit wydatków**, **Środki / limit API**, **Limit zapytań**, odrzucony klucz, niedostępny model, przekroczenie czasu i awarię dostawcy. Odpowiednie komunikaty głosowe obsługują siedem języków odpowiedzi. Znany błąd wpływa na stan połączenia; zmiana klucza unieważnia ten status, a udana odpowiedź głosowego API go usuwa. Test dostępu do modelu nie usuwa błędu salda. Starszy wpis bez kodu pozostaje ogólnym błędem API. Po wysłaniu akcji HA pierwszeństwo ma brak potwierdzenia jej wykonania: przed ponowieniem sprawdź stan urządzenia. [Rozwiązywanie problemów](troubleshooting.md#środki-api-i-limity-zapytań).

## Home Assistant

HA jest opcjonalny dla wszystkich trzech backendów. Bez niego przygotuj głośnik z wyborem **Na razie bez Home Assistant**, do rozmów i natywnych timerów. Każde urządzenie nadal wymaga sparowania w Google Home, własnego bootstrap/OAuth i słyszalnego testu.

Wspólny formularz MCP jest w **Asystent AI → Połączenia**. Używaj jednego zgodnego [serwera ha-mcp](https://github.com/homeassistant-ai/ha-mcp) z interfejsem `ha_*` opisanym w [README](../../README.pl.md#wymagania). Wbudowana integracja MCP w HA nie jest jego bezpośrednim zamiennikiem. Pomoc **Skąd wziąć adres HA-MCP?** opisuje oba warianty:

| Instalacja HA-MCP | Skąd pobrać pełny endpoint |
| --- | --- |
| Integracja HA-MCP Server wewnątrz HA | Ustawienia → Urządzenia i usługi → HA-MCP → Konfiguruj; włącz Sieć lokalna, zatwierdź, otwórz ponownie i skopiuj lokalny URL direct access, zwykle port 9584 |
| Aplikacja/dodatek Home Assistant MCP Server | Ustawienia → Aplikacje/Dodatki → Home Assistant MCP Server → uruchom → Logi; skopiuj pełny MCP Server URL, zwykle port 9583 |

Wklej cały URL z tajną ścieżką. Typowy wariant z tajnym URL pozostawia Bearer pusty; inny zgodny serwer może wymagać tokenu. Adres panelu HA ani sam host/port nie są endpointem. Puste pole zapisanego URL zachowuje adres; zmiana adresu bez tokenu usuwa stary token. Zapisz i sprawdź dostęp: **Połączono** pojawia się po udanym teście bieżącego połączenia. Zmiana danych unieważnia test. Po zmianie MCP uruchom ponownie obsługę działających głośników.

To samo połączenie służy lokalnemu HA, Codex CLI i obu adapterom API. Po udanym teście MCP **Preferuj lokalne Home Assistant** włącza się, jeśli nie zapisano wcześniej wyboru; jawne wyłączenie jest zachowane. Bez potwierdzonego połączenia nie włącza się automatycznie. Udostępnij wybrane encje Assistowi dla natywnej ścieżki lokalnej; to nie ogranicza wszystkich narzędzi MCP. [Pełna instrukcja HA](first-run.md#połączenie-z-home-assistant).

## Głośniki, nazwy, pokoje i firmware

Wykrywanie odczytuje ogłoszenia mDNS Google Cast i początkowo nazwę podaną przez głośnik. Nie wymaga HA. Tożsamość weryfikuje UUID/MAC; sama nazwa lub IP nie wystarcza. Skan jest świeży przez pięć minut. Przygotowanie może ponowić wykrywanie nieprzygotowanego urządzenia. Reset fabryczny może zmienić UUID: wybierz aktualny wpis i usuń nieaktywny stary profil.

| Element | Działanie |
| --- | --- |
| Nazwa w Spoofoogle | Edytowalna etykieta lokalna; nie zmienia Google Home/HA ani tożsamości |
| Pokój lokalny | Stały lokalny ID, dostępny bez HA; zmiana nazwy zachowuje przypisania |
| Pokój HA | Stabilne ID obszaru/urządzenia z HA, dopasowanie przez UUID Cast głośnika |
| Mapowanie do HA | Jawny wybór obszaru; zapis stosuje go do głośników przypisanych do tego lokalnego pokoju i włącza im HA po potwierdzonym odczycie |
| Firmware/kompilacja | Odczytane metadane Cast z ostatniego skanu, zachowane w cache; brak danych oznacza nieudany odczyt |

Przypisanie HA wymaga wykrycia głośnika przez Google Cast w HA. Zmiana trybu HA i ręczny edytor pokoju urządzenia wymagają wcześniejszego wyłączenia obsługi. Bezpośredni wybór pokoju w Mowa i pokoje automatycznie zatrzymuje/wznawia objęty zmianą proces i potwierdza zapis przypisania. Późniejsze dodanie HA nie wymaga reinstalacji. Informacja o firmware pokazuje wersję; nie pobiera, nie wgrywa ani nie aktualizuje firmware.

Wykonaj [sekwencję przygotowania](first-run.md#5-przygotuj-i-sprawdź-każdy-głośnik): wspólny TLS jest automatyczny, a okno pobierania urządzenia trwa do pięciu minut. Po restarcie i uruchomieniu wskazanego głośnika zadaj pytanie podczas odliczania. Pomocnik może pobrać własny baseconfig i OAuth bez otwierania nieograniczonego Internetu dla głośnika. Potwierdź wyłącznie faktycznie słyszalną, poprawną odpowiedź.

Udany test konfiguracji jest dowodem historycznym. Sam proces menedżera albo pliki TLS nie potwierdzają bieżącej gotowości głosu. Po restarcie głośnik może czekać na nowe pytanie/połączenie głosowe. Pomocnicze zdarzenia `play.googleapis.com`/`www.googleapis.com` pozostają diagnostyczne, gdy natywna mowa działa; odrzucenie połączenia głosowego S3 wpływa na gotowość.

Gdy pokoje HA są dostępne, **Nazwy głośników i pokoje** oferują bezpośredni wybór pokoju HA przy każdym głośniku. Zapis korzysta z tego samego potwierdzanego mapowania w tle, zatrzymuje tylko objęte zmianą aktywne głośniki i następnie je wznawia. Nie przenosi po cichu innych głośników z istniejącego pokoju lokalnego. Sekcja **Pokoje lokalne i mapowanie HA** jest opcjonalna/zwijana; pozostaje dostępna bez HA, przy pustej/niedostępnej liście, istniejącym niemapowanym przypisaniu albo po jawnym wyborze **Wybierz pokój lokalny**. Głośnik bez przypisania HA można przygotować w widocznym trybie bez HA, gdy nie ma pomieszczeń; istniejące przypisanie HA i ręczny wybór użytkownika mają pierwszeństwo.

## Mowa i lokalne komendy

Sekcja **Głos** oddziela język/model rozpoznawania Whisper od języka odpowiedzi/głosu Piper. Pobierz i sprawdź model przed zapisaniem wyboru. Samo pobranie nie przełącza modelu. Automatyczne rozpoznawanie może pomylić język krótkiej komendy. Zaawansowane podpowiedzi Whispera kierują słownictwem, a nie zastępują transkrypcji.

Zapisany język Whispera wybiera pasujący, zweryfikowany katalog w `app/assets/local_commands/`; brakujący lub błędny zestaw oznacza EN, a `auto` zawsze używa EN. To wydanie zawiera PL, EN, DE, FR, ES, IT i NL. Własne pola są zapisane osobno i pozostają zachowane po późniejszym dodaniu katalogu innego języka. Język UI nie tłumaczy własnych fraz, jednostek, aliasów pokojów ani kontekstu domu. Angielski panel z polskim rozpoznawaniem celowo pokazuje polskie przykłady mówienia, z oznaczeniem języka rozpoznawania. Inne komendy wybiera się w ustawieniach Whispera/profilu. [Edytowalne frazy, jednostki i liczebniki](voice-commands.md).

### Odświeżanie urządzeń Home Assistant głosem

Domyślne frazy synchronizacji i statusu PL/EN/DE/FR/ES/IT/NL zależą od profilu Whispera. „Zsynchronizuj urządzenia” odświeża wspólne metadane encji/urządzeń/pokojów, a nie bieżące stany, parowanie sprzętu ani integracje HA. Po krótkim potwierdzeniu praca może trwać w tle; zadanie ma budżet 30 sekund. Równoległe żądania współdzielą zadanie, a szybkie powtórzenie używa jego wyniku. Nieudana synchronizacja zachowuje stary katalog. Dla nowych encji sprawdź udostępnienie Assistowi. [Działanie komend](voice-commands.md). Odpowiedź synchronizacji zależy od Pipera i obsługuje te same siedem języków; język panelu nie wybiera języka komend ani odpowiedzi.

## Timery natywne

Timer należy do głośnika; dla niezależnych timerów używaj nazw. Ustawianie, odczyt, anulowanie i zatrzymanie wykonuj głosem przy właścicielu. Wyłączenie timera innego głośnika nie jest zaimplementowane. Niepotwierdzone wyłączenie pozostaje niepotwierdzone.

Do testu dzwonka wybierz głośnik w **Timerach** i wykonaj pokazaną komendę na pięć sekund. Przykład korzysta z zapisanych fraz i jednostki sekund. Zatrzymaj dzwonek pokazaną frazą. Natywne operacje wymagają rozmowy głosowej; nie ma testu jednym kliknięciem ani ustawiania natywnego timera z panelu. Dawny trzysekundowy test lokalny/Cast jest widoczny tylko dla starszego transportu. Nie włączamy zastępczego dzwonka Cast. [Problemy z timerami](troubleshooting.md#test-dzwonka-timera).

## Wybór odpowiadającego głośnika i transkrypcje

Wspólny tryb arbitrażu jest w **Ustawienia → Który głośnik odpowiada?**, a szczegółowe porównania w **Diagnostyce**. To reguła dla domu, nie pojedynczego profilu. Wydanie nie zmienia istniejącego trybu ani nie gwarantuje wygranej najbliższego mikrofonu. Porównuj prawdziwe wypowiedzi w sąsiednich pokojach: wzmocnienie, akustyka i czas zgłoszeń się różnią.

Świeża instalacja włącza transkrypcje z **retencją sześciu godzin**; nagrania są wyłączone. Zapis i retencję zmienisz w **Ustawieniach**. Aktualizacja zachowuje wybory prywatności. [Przepływ danych i klucze](privacy.md).

## Nazwa asystenta, jednostki i czas

Nazwę asystenta (domyślnie **Spoofoogle**) i neutralną/żeńską/męską formę wypowiedzi ustawisz w **Asystent AI → Kontekst → Tożsamość asystenta**. Celsjusze/Fahrenheity, format 12/24 h i strefa czasowa są w **Odpowiedzi → Jednostki i czas**. Wybierz Wszystkie głośniki dla wspólnych ustawień lub jeden głośnik dla jego nadpisania. Forma wypowiedzi dotyczy słów modelu, nie głosu Pipera ani słowa wybudzającego Google.

Domyślnie używamy Celsjuszy, 24 h, formy neutralnej i strefy `server`. `server` oznacza strefę systemu serwera Spoofoogle — może to być UTC. Nie zgadujemy lokalizacji głośnika ani nie pobieramy strefy HA. Możesz wpisać nazwę IANA, np. `Europe/Warsaw`. Zmiany czasu letniego i zimowego wynikają z bazy stref. Każde pytanie AI dostaje aktualny czas lokalny, przesunięcie UTC i żądany format. Preferencje nie zmieniają zegara serwera ani konfiguracji urządzeń.

Codex CLI, OpenAI i DeepSeek otrzymują te same preferencje w rzeczywistych instrukcjach. Zmiany obowiązują od następnego pytania; trwała sesja Codexa odświeża instrukcje, gdy jest to potrzebne. Model może popełnić błąd mimo instrukcji. Lokalne odpowiedzi temperatury HA z jawną, obsługiwaną jednostką C/F są również formatowane do wybranej jednostki, bez zmieniania wartości czujnika. Gotowe odpowiedzi HA o godzinie/dacie pochodzą z HA i stosują jego konfigurację; preferencja zegara AI dotyczy odpowiedzi AI.

Fabryczne instrukcje systemowe mają warianty PL/EN/DE/FR/ES/IT/NL wybierane według **języka odpowiedzi Pipera**, niezależnie od języka panelu i rozpoznawania Whispera. Własne instrukcje i fakty domu pozostają w oryginalnym brzmieniu. Fabryczna instrukcja techniczna nie jest już pokazywana jako edytowalne fakty domu. W zwykłej instalacji wspólne fakty są zapisane osobno od kodu, więc ich edycja nie zmienia fabrycznego pliku instrukcji. Podgląd rzeczywistego kontekstu pokazuje instrukcje faktycznie przekazywane backendowi.

Zakładka Kontekst pokazuje od razu bazowe instrukcje asystenta, domyślnie zablokowane z jawną opcją edycji. Osobne, opcjonalne pole na własne fakty uzupełnia te instrukcje; puste pole nie oznacza pustego kontekstu AI. Tekst podglądu nie jest kopiowany do zapisywanych informacji o domu.

## Edycja bazowych instrukcji asystenta

Otwórz **Asystent AI → Kontekst → Instrukcje asystenta** i wybierz **Wszystkie głośniki**. Pole jest początkowo zablokowane. **Odblokuj edycję** uruchamia szkic; **Zapisz instrukcje** zapisuje go i ponownie blokuje pole. **Anuluj** odrzuca szkic. **Przywróć fabryczne** wstawia bieżący tekst fabryczny jako szkic i też wymaga zapisu. Nie usuwa faktów domu, tożsamości ani instrukcji innych języków.

Własne wersje są przypisane do **języka odpowiedzi Pipera**, niezależnie od języka panelu i rozpoznawania Whispera. Własne PL pozostaje zapisane po zmianie na EN; EN ma osobną wersję. Gdy brakuje fabrycznego zestawu języka, używamy EN, a edytor pokazuje różnicę między językiem zestawu i odpowiedzi. Zapis własnej wersji zachowuje jej tekst do następnej edycji lub przywrócenia; niezmienione fabryczne instrukcje mogą otrzymywać poprawki z wydaniami.

Bazowe instrukcje są oddzielone od automatycznej nazwy, formy wypowiedzi, języka odpowiedzi, jednostek temperatury, preferencji zegara oraz danych urządzenia i czasu z danej tury. Te dane nadal pochodzą ze zwykłych ustawień. Fakty domu również pozostają osobne. Pełny podgląd pokazuje złożone instrukcje systemowe wybranego backendu; historia rozmowy oraz aktualne wyniki narzędzi są dołączane podczas pytania. Jako instrukcje podajemy tylko aktywny język; pozostałe zapisane wersje nie trafiają do danych tury modelu.

Fabryczne pliki są razem w `app/voice_agent/`: `AGENTS.pl.md` i `AGENTS.en.md` zawierają zasady bazowe; `instructions.pl.json` i `instructions.en.json` zawierają szablony języka, preferencji, API i przygotowania sesji. Python sprawdza wersjonowany format i dopuszczalne pola szablonów, a następnie składa tekst. Zachowana jest zgodność ze starym plikiem wejściowym `AGENTS.md` i własnymi instrukcjami istniejących instalacji.

Własne wersje są w `agent_context.json → instruction_overrides`, w dotychczasowym mechanizmie wspólnej konfiguracji i dziedziczenia. To dane użytkownika: nie trafiają do publicznych źródeł i są zachowywane w aktualizacjach oraz kopiach. Przywracanie zapisuje wybór wersji fabrycznej, zamiast kopiować jej tekst do danych użytkownika, dzięki czemu późniejsze poprawki fabryczne obowiązują. Limit jednej wersji to 16 000 znaków, a wszystkich razem 48 000. Dotychczasowe fakty domu i własne pliki instalacji pozostają zachowane.

## Podpowiedzi kontekstu HA, temperatura i lista modeli

Pomocniczy dobór kontekstu HA używa słownictwa PL/EN/DE/FR/ES/IT/NL z `app/assets/ha_intents/`. Sprawdza granice słów i zapisane aliasy pokoi, ustawia trafne pokoje przed limitem wyników oraz zachowuje pozostałych kandydatów. Kontekst tożsamości zawiera nazwy/ID/pokoje, bez zapisanych stanów urządzeń. Opcjonalny bieżący odczyt świateł używa wyłącznie `ha_search`; rozpoznane polecenia sterujące i pytania złożone zawierające czasowniki sterowania pomijają to usprawnienie. Akcje nadal obsługuje zwykły tor HA/MCP.

Opcjonalna ścieżka dokładnych pytań o temperaturę nadal wybiera czujnik przez `local_temperature_queries.json`. Odpowiedź nie wymyśla nazwy pokoju. Język wynika z Pipera, jednostki z preferencji asystenta, a przeliczane są tylko odczyty z jawną jednostką C/F. Brak odczytu daje przetłumaczony komunikat niedostępności. Teksty temperatury są w `ha_intents/temperature.json`.

Lista modeli API pochodzi od wybranego dostawcy i konta; nie ukrywa nowych rodzin OpenAI ani wariantów pro przez sztywną listę generacji. Gdy dostawca podaje wejściowe/wyjściowe modalności tekstowe, uwzględniamy je; w pozostałych przypadkach wykluczamy znane nazwy zadań nietekstowych. Identyfikatory DeepSeek pozostają zgodne z dotychczasową walidacją dostawcy. To lista kandydatów, nie potwierdzenie zgodności z Responses i każdą opcją: [OpenAI zwraca podstawowe metadane dostępności](https://developers.openai.com/api/reference/resources/models/methods/list), a [DeepSeek opisuje dodatkowo modalności](https://api-docs.deepseek.com/api/list-models/). Pobieranie listy wykonuje odczyty metadanych, bez generowania odpowiedzi i automatycznej zmiany wybranego modelu.

Starszy parser timerów zachowuje zgodność. Jednostki/liczebniki PL/EN i domyślne zakończenia rozmowy korzystają z katalogów komend lokalnych; pozostałe słownictwo zgodności jest w `app/assets/speech_compat/time_data.json`. Gramatyka zgodności pozostaje w Pythonie. Usunięto nieużywany słownik pokoi oraz tabelę WORDS.

### Migracja dawnych ustawień kończenia rozmowy

Podczas inicjalizacji konfiguracji stare pole `conversation_end_phrases` jest usuwane ze wspólnych ustawień, nadpisań głośników i ich wynikowych konfiguracji. Własne frazy trafiają do `voice_command_profiles[whisper_language].phrases.conversation_end`, zastępując domyślne frazy tylko tej czynności. Już zapisane zakończenia w nowym formacie, również jawna pusta lista, zachowują pierwszeństwo. Pozostałe komendy i zapisane profile językowe pozostają bez zmian. Rozpoznane dawne listy fabryczne są usuwane, aby wartości domyślne pochodziły z katalogu języka rozpoznawania. Nowe instalacje nie zapisują starego pola.

Kopie zmienianych plików są przechowywane prywatnie w `runtime/config_migrations/conversation-end-*/`. Migracja sprawdza wszystkie planowane zmiany przed zapisem i nie powtarza wykonanych przeniesień. Wspólne ustawienia są zmieniane na końcu, aby można było wznowić przerwaną operację. Błąd zapisu przywraca wcześniejsze wartości. Kopia wykonywana przez aktualizator pozwala również odtworzyć pierwotną konfigurację, jeśli nowa wersja nie przejdzie kontroli uruchomienia. Tor głosowy korzysta wyłącznie z obecnych profili komend; stara nazwa jest obsługiwana tylko na granicy migracji/importu.

### Nieudany zapis ustawie?

Przed zapisem wsp?lnych ustawie? mowy lub AI backend sprawdza wynik dla wszystkich g?o?nik?w obj?tych zmian?, razem z ich nadpisaniami. Konflikt odrzuca zmian? przed zapisem konfiguracji. Zapis i odczyt kontrolny korzystaj? z transakcji z mo?liwo?ci? odzyskania: wcze?niejsze pliki i dowi?zania s? zachowane prywatnie w `runtime/settings_backups/`. Niedoko?czony zapis oznaczony plikiem `runtime/settings_transaction.json` jest odtwarzany przy inicjalizacji pod blokad? konfiguracji. B??d zapisu lub odczytu kontrolnego przywraca wcze?niejsze warto?ci. Kopie pozostaj? danymi u?ytkownika na serwerze i nie trafiaj? do publicznych eksport?w. B??d dopisania pomocniczego dziennika zmian nie zamienia poprawnie zatwierdzonego zapisu w komunikat o niepowodzeniu.


Gdy transakcja ustawie? ma trwale zapisane zako?czenie, b??d usuwania jej pliku jedynie odk?ada sprz?tanie. Nie zamienia zatwierdzonego zapisu w niepowodzenie i nie przywraca starszych warto?ci.

## Zakres języków mowy

Panel pozostaje PL/EN. Funkcje głosowe mają pasujące zestawy PL, EN, DE, FR, ES, IT i NL:

| Funkcja | Źródło języka |
| --- | --- |
| Komendy timerów/synchronizacji/kończenia rozmowy, rozpoznawanie muzyki i reguły ponownego rozpoznawania | Zapisany język Whispera; auto używa EN |
| Bazowe instrukcje, zasady API, instrukcje nazwy/rodzaju/jednostek/czasu | Język odpowiedzi asystenta (Piper) |
| Odpowiedzi timerów/synchronizacji/systemu/błędów API, muzyki i nazwy jednostek temperatury | Język odpowiedzi asystenta (Piper) |

Muzyka pozwala też jawnie nadpisać język rozpoznawanych komend. Fakty domu, własne instrukcje, nadpisania komend, nazwy, aliasy i identyfikatory encji nigdy nie są automatycznie tłumaczone. Przełączenie języka wybiera zapisany profil; nie nadpisuje innego języka. Reset instrukcji dotyczy tylko danego języka odpowiedzi. Synteza wymaga pobranego, zgodnego modelu Pipera. HA/MCP może zwrócić własny tekst; obsługa języka przez natywny tor HA i dostępność encji zależą od instalacji HA, nie tylko od pliku tłumaczenia Spoofoogle.

Fabryczne instrukcje są w `app/voice_agent/AGENTS.KOD.md` i `instructions.KOD.json`. Komunikaty API i słownictwo ponownego rozpoznawania są w `app/assets/speech_messages/`. Należą do manifestu kodu i identyfikatora wersji procesu. Własne zmiany pozostają w prywatnej konfiguracji; aktualizator je zachowuje.

Gotowe komunikaty głosowe są w `app/assets/speech_messages/system.json`, pod stałymi identyfikatorami, z tłumaczeniami PL/EN/DE/FR/ES/IT/NL. `speech_system_messages.py` tylko wczytuje i sprawdza katalog, wybiera język odpowiedzi oraz wstawia argumenty szablonu, np. `count` i `owners`. Treść, interpunkcja i odstępy pozostają zachowane. Kod wywołujący używa identyfikatorów zamiast polskich zdań. Brak zestawu języka oznacza EN; nieznany identyfikator wywołuje błąd zamiast trafiać do wypowiedzi. To plik kodu zarządzanego aktualizacjami, osobny od własnych komend i instrukcji użytkownika.

## Claude Code

Na serwerze zainstaluj [Claude Code](https://code.claude.com/docs/en/setup) i zaloguj się poleceniem `claude auth login`, na koncie użytkownika, który uruchamia Spoofoogle. W **Asystent AI → Połączenia** wybierz **Claude Code**, model (domyślnie Haiku) i zapisz. Zapis sprawdza logowanie, bez zadawania pytania modelowi.

Pytania korzystają z limitów abonamentu Claude. Zmienna `ANTHROPIC_API_KEY` jest celowo pomijana, aby nie naliczać opłat za API. Claude ma dostęp tylko do wyszukiwania w internecie i narzędzi `ha_search`, `ha_get_state`, `ha_call_service`, `ha_list_floors_areas` i `ha_get_skill_guide`; nie ma dostępu do plików ani terminala. Dla każdego działającego głośnika czeka w tle jeden gotowy proces Claude Code, który zajmuje pamięć RAM.

## Rozpoznawanie mowy przez Groq

W **Mowa i pokoje → Głos → Zamiana mowy na tekst** wybierz **Groq API**, wklej klucz z [konsoli Groq](https://console.groq.com/keys) i zapisz. Wybór dotyczy wszystkich głośników. Używany jest model `whisper-large-v3-turbo`, a przy ponownej próbie rozpoznania `whisper-large-v3`.

Lokalny model Whisper nadal jest potrzebny: przejmuje rozpoznawanie, gdy Groq nie odpowiada. Po błędzie Groq jest pomijany przez 60 sekund.

## Głos z chmury Azure

W **Mowa i pokoje → Głos z chmury** wybierz **Azure Speech**, region swojego zasobu Azure Speech, wpisz głos, np. `pl-PL-ZofiaNeural`, `pl-PL-AgnieszkaNeural` lub `pl-PL-MarekNeural`, wklej klucz zasobu i zapisz. Zapis sprawdza klucz oraz dostępność głosu w tym regionie. Wybór dotyczy wszystkich głośników; prędkość mowy jest taka jak dla Pipera.

Odpowiedzi są syntezowane przez neuronowe głosy Azure jako WAV 24 kHz. Lokalny głos Pipera nadal jest potrzebny: mówi, gdy Azure nie odpowiada. Po błędzie Azure jest pomijany przez 60 sekund. Darmowy plan Azure (F0) obejmuje 0,5 mln znaków miesięcznie.
