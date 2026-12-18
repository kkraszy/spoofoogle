# Prywatność i przepływ danych

## Przetwarzanie lokalne i AI w chmurze

Whisper lokalnie transkrybuje dźwięk, a Piper lokalnie syntezuje odpowiedzi. Wybrany backend chmurowy otrzymuje rozpoznany tekst, rozmowę głośnika oraz skonfigurowany kontekst domu/urządzenia potrzebny do obsługi. Codex CLI korzysta z własnego logowania ChatGPT; OpenAI API i DeepSeek API z osobnych kluczy dostawców. Odpowiednie dane wejściowe i wyniki narzędzi HA mogą trafiać do wybranego dostawcy. Lokalna mowa nie oznacza działania całego asystenta offline.

Żądania Home Assistant korzystają z zapisanego MCP. Lokalny tor HA nadal komunikuje się z HA; dla obsługiwanych komend może ominąć zapytanie do chmurowego AI. Wyszukiwanie WWW DeepSeek jest wyłączone w integracji. Opcjonalne wyszukiwanie OpenAI podlega jego zasadom. Retencja i rozliczenia po stronie dostawcy wynikają z jego warunków.

## Zapisane dane i ustawienia domyślne

| Dane | Postępowanie |
| --- | --- |
| Transkrypcje panelu | Włączone po świeżej instalacji, retencja sześć godzin; zmiana/wyłączenie w Ustawieniach |
| Nagrania audio | Domyślnie wyłączone; podczas przetwarzania może istnieć tymczasowy dźwięk |
| Metryki operacyjne | Ograniczone lokalne logi: czasy, wyniki transportu i dozwolone kategorie/status/kody błędów API |
| Ostatni błąd dostawcy | Prywatny lokalny status powiązany z odciskiem klucza; bez surowej treści błędu, klucza i pytania |
| Stan timerów | Lokalny stan per głośnik; żądanie wysłania/anulowania nie dowodzi wykonania na urządzeniu |
| Firmware/kompilacja | Odczytane metadane wersji zachowane przy głośniku; bez pobierania binarnego firmware |
| Saldo/limity | Odczyt na żądanie zapisanego konta, cache w pamięci serwera 60 sekund; może obejmować aktywność całego konta Codex |
| Język UI / wybrany głośnik | Preferencje przeglądarki, niezależne od języka mowy i danych logowania |

Ponowny instalator zachowuje wybory prywatności, również wyłączone transkrypcje. Wyłączenie ich zapisu nie zatrzymuje wysyłania tekstu potrzebnego do odpowiedzi AI. Dodatkowe przechwytywanie diagnostyczne ma własne ustawienia; przed włączeniem sprawdź Ustawienia/Diagnostykę. Przykłady mówienia oraz nazwy urządzeń i pokojów pozostają konfiguracją użytkownika także w angielskim interfejsie.

## Przygotowanie urządzenia i dane logowania

Przygotowanie może pobrać własną konfigurację bootstrap/OAuth wybranego głośnika w oknie do pięciu minut. Zgoda jest domyślnie zaznaczona, można ją odznaczyć, a pobranie zaczyna się wyłącznie w toku przygotowania. Cache jest związany z tożsamością urządzenia i potrzebny do zgodności; nie jest przenoszony na nową tożsamość Cast ani dodawany do eksportu źródeł.

Panel zapisuje lokalnie skrót hasła. Dane API/MCP, także tajna ścieżka URL, mają ograniczone uprawnienia plików i nie wracają w stanie panelu. Codex ma własny magazyn logowania. UI otrzymuje wyłącznie informacje o obecności/źródle klucza, a nie jego wartość. Usunięcie zapisanego klucza zachowuje backend i nie unieważnia klucza u dostawcy. Klucz ze środowiska zmienia się na serwerze.

Odczyt konta nie wysyła pytania AI ani akcji HA. DeepSeek otrzymuje własny klucz do odczytu salda. Codex pyta zalogowane konto; wyniki mogą obejmować inne aplikacje tego konta. Link rozliczeń OpenAI otwiera stronę dostawcy; Spoofoogle nie zbiera klucza administracyjnego do organizacyjnych rozliczeń.

## Udostępnianie i wydania źródeł

Kopie instalacji zawierają wrażliwą konfigurację, logi i tożsamości urządzeń. Nie publikuj runtime/, logs, modeli, OAuth, nagrań, zrzutów ruchu, kluczy ani logowania Codexa. Użyj [czystego eksportu](development.md), sprawdź manifest i uruchom audyt. .gitignore nie oczyszcza istniejącego commita ani archiwum. Ujawnione dane logowania unieważnij u wystawcy i sprawdź opublikowaną historię. Publiczne źródła nie zawierają danych domu/kont ani wag modeli. [Bezpieczeństwo](../../SECURITY.md).

## Prywatne kopie

Własne instrukcje asystenta, fakty o domu, mapowania lokalnych pokoi i edycje komend dla języków są danymi użytkownika. Transakcje konfiguracji zachowują wybrane pierwotne pliki/dowiązania w `runtime/settings_backups/`, a migracje dawnych komend w `runtime/config_migrations/`. Kopie wydań w `runtime/updates/backups/` mogą zawierać także klucze, dane tożsamości urządzeń oraz logi/transkrypcje procesów. Te prywatne katalogi są wyłączone z eksportów źródeł i pozostają lokalnie.

Retencja transkrypcji wynosząca sześć godzin dotyczy bieżących logów, a nie wcześniejszej prywatnej kopii. Kopie nie są automatycznie usuwane. Przed usunięciem niepotrzebnych kopii sprawdź, czy operacja została zakończona; nigdy nie usuwaj niedokończonej transakcji ani środowiska używanego przez `.venv`. [Odzyskiwanie i przechowywanie kopii](updates.md).

Jeśli wybierzesz Groq do rozpoznawania mowy, nagranie każdego pytania (z głosem) jest wysyłane do Groq. Claude Code otrzymuje rozpoznany tekst, rozmowę, skonfigurowany kontekst i wyniki narzędzi HA, tak jak pozostałe backendy AI. Obie opcje są domyślnie wyłączone. Jeśli wybierzesz głos Azure, tekst każdej odpowiedzi jest wysyłany do Microsoft Azure; to również jest domyślnie wyłączone.
