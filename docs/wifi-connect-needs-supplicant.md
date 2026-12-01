# Причина установлена по коду драйвера: `CONNECT_IND` — не результат join, а подтверждение supplicant-цикла

Boot `bbc1f1ad`. Прочитан полный `slsi_rx_connect_ind` (`rx.c:1310-1430`).

## Что делает драйвер при `CONNECT_IND`

```c
fw_result_code = fapi_get_u16(skb, u.mlme_connect_ind.result_code);
...
if (fw_result_code != FAPI_RESULTCODE_SUCCESS) {
        SLSI_NET_ERR(dev, "Connect failed. FAPI code:%d\n", fw_result_code);
        status = WLAN_STATUS_UNSPECIFIED_FAILURE;
} else {
        ... peer->assoc_ie обязателен ...
        peer->uapsd/tspec ...
}
```

`0x800C` приходит в `MLME_CONNECT_IND` — это финальный результат **того же** запроса, который был
принят в `CONNECT_CFM`. Прошивка сама ретраит (интервалы ~6 и ~14 с), поэтому код повторяется.

## Ключевой факт из `mlme.c:2328`

Перед отправкой запроса драйвер передаёт в прошивку `rss`: **только** SSID IE и RSSE (RSN) —

```c
p = fapi_append_data(req, NULL, 2 + sme->ssid_len + rsse_len);
*p++ = WLAN_EID_SSID;  *p++ = sme->ssid_len;
memcpy(p, sme->ssid, sme->ssid_len);
if (rsse_len) slsi_mlme_connect_rsse_copy(&rsse, p, rsse_len);
```

**Ничего из EAPOL.** Ни ключа, ни MIC-контекста, ни control-port (последний драйвер вообще
не поддерживает — `-EOPNOTSUPP`). А на ветке успеха драйвер ждёт `peer->assoc_ie`, то есть готовый
`ASSOC_REQ`, сформированный хостом.

## Вывод

Прошивка MLME не делает 4-way сама: она ждёт, что хост даст ей ассоциацию с уже
подготовленным security-контекстом. Именно это делает `wpa_supplicant`. Сырой
`NL80211_CMD_CONNECT` без процесса, который проведёт EAPOL, физически не может получить
`result_code == SUCCESS` — `0x800C` это и означает: «хост-запрос не может быть выполнен».

Третья гипотеза из `wifi-800c-is-join-verdict.md` подтверждается кодом: **нужен supplicant или
свой EAPOL-цикл**, а не другой набор атрибутов CONNECT.

## Что это меняет в плане

- Дальше перебирать атрибуты `NL80211_CMD_CONNECT` бессмысленно — путь закрыт.
- Вендорный bionic `wpa_supplicant` не стартует вне Android (см. `wifi-vendor-supplicant-exits-silently.md`):
  `rc=255`, ноль вывода, `logd` не помогает.
- Остаётся: (а) свой минимальный supplicant/EAPOL поверх nl80211, (б) разобрать bionic-старт
  вендорного бинарника, (в) вернуть Android-framework-путь.

Оценка: (а) — EAPOL-2454 через netdev + nl80211 key API. Проверено по `cfg80211_ops`:
реализованы **только** `.add_key` и `.del_key` (`cfg80211_ops.c:2699-2700`), а `.set_key` в этой
версии ядра — часть того же `add_key` (`cfg80211_ops.c:208,234` вызывают `slsi_mlme_set_key`).
То есть прошивка умеет принимать ключи от хоста — EAPOL-цикл в userspace реализуем.
