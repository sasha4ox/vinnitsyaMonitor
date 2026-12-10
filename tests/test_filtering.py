import pytest

from vinnytsia_monitor.pipeline.engine import evaluate
from vinnytsia_monitor.pipeline.models import Label


def test_city_shelter_notice_is_published(catalog):
    decision = evaluate("Вінниця також перебувайте в безпечному місці", catalog)

    assert decision.should_forward
    assert decision.geographically_relevant
    assert decision.label is Label.VINNYTSIA_RELEVANT
    assert "vinnytsia" in decision.location_ids
    assert "Local Alert" in decision.matched_rules
    assert any(reason.startswith("Accepted:") for reason in decision.reasons)


@pytest.mark.parametrize(
    "text",
    [
        "Курсом на Писарівку/Вінницькі Хутори",
        "Шахед летить на Вінницю",
        "БПЛА в напрямку Зарванців",
    ],
)
def test_heading_toward_a_configured_place_is_published(catalog, text):
    decision = evaluate(text, catalog)

    assert decision.geographically_relevant
    assert decision.should_forward
    assert decision.label is Label.VINNYTSIA_RELEVANT
    assert decision.safety_hits == ()
    if "Писарівку" in text:
        assert decision.location_ids[0] == "vinnytski_khutory"
        assert "pysarivka" in decision.location_ids
        assert any(reason.startswith("Geographic match: Вінницькі Хутори") for reason in decision.reasons)
        assert any(reason.startswith("Also named: Писарівка") for reason in decision.reasons)


def test_heading_toward_another_town_is_not_local(catalog):
    decision = evaluate("Курсом на Жмеринку", catalog)

    assert decision.should_forward is False
    assert decision.geographically_relevant is False
    assert decision.label is Label.OTHER_REGION


def test_nationwide_alert_does_not_match(catalog):
    decision = evaluate("Повітряна тривога по всій Україні", catalog)

    assert decision.should_forward is False
    assert decision.geographically_relevant is False
    assert decision.label is Label.UKRAINE_GENERAL


def test_other_cities_in_the_oblast_do_not_match(catalog):
    decision = evaluate("Жмеринка, Калинівка, Хмільник", catalog)

    assert decision.should_forward is False
    assert decision.label is Label.OTHER_REGION
    assert decision.location_ids == ()


def test_oblast_without_the_city_does_not_match(catalog):
    decision = evaluate("Вінницька область", catalog)

    assert decision.should_forward is False
    assert decision.geographically_relevant is False
    assert decision.label is Label.OTHER_REGION


def test_city_mention_inside_an_oblast_notice_still_matches(catalog):
    decision = evaluate("У Вінниці та Вінницькій області тривога", catalog)

    assert decision.should_forward
    assert decision.label is Label.VINNYTSIA_RELEVANT
    assert "vinnytsia" in decision.location_ids


def test_adjective_alone_is_not_the_city(catalog):
    decision = evaluate("Вінницькі новини сьогодні", catalog)

    assert decision.label is Label.UNCERTAIN
    assert decision.should_forward is False


def test_district_without_the_city_is_regional(catalog):
    decision = evaluate("Вінницький район без деталей", catalog)

    assert decision.label is Label.OTHER_REGION
    assert decision.should_forward is False


@pytest.mark.parametrize(
    "text",
    [
        "у Вінниці відбій тривоги",
        "В Виннице тревога",
        "Stay inside in Vinnytsia",
        "ВІННИЦЯ",
        "Він\u200bниця також перебувайте в укритті",
        "Стрижавка: перебувайте в укритті",
        "біля Агрономічного тихо",
        "Лука–Мелешківська: тривога",
        "мешканців Зарванців просять пройти в укриття",
        "Якушинці залишаються в укритті",
        "Курсом на Луку",
        "у Бучмах тривога",
        "Тяжилів, залишайтесь в укритті",
        "рух Немирівським шосе",
        "на Замості вибухи",
        "ТЯЖИЛІВ / ЧЕХОВА / МАСЛОЖИР",
        "ЛУКА / ХУТОРИ / АКАДЕМІЧНИЙ / ЦАРИНА / СТАРЕ МІСТО / ПОДІЛЛЯ",
    ],
)
def test_inflection_spelling_and_nearby_places_match(catalog, text):
    decision = evaluate(text, catalog)

    assert decision.geographically_relevant
    assert decision.should_forward
    assert decision.label is Label.VINNYTSIA_RELEVANT


def test_nearby_place_does_not_require_an_alert_keyword(catalog):
    decision = evaluate("Вінницькі Хутори, залишайтесь в укритті", catalog)

    assert decision.should_forward
    assert decision.location_ids == ("vinnytski_khutory",)


def test_threat_and_city_matches_the_all_rule(catalog):
    decision = evaluate("Є загроза для Вінниці", catalog)

    assert decision.should_forward
    assert "Relevant Event" in decision.matched_rules


def test_threat_without_the_city_is_not_enough(catalog):
    decision = evaluate("Є загроза для Жмеринки", catalog)

    assert decision.should_forward is False
    assert decision.label is Label.OTHER_REGION
    assert "Relevant Event" not in decision.matched_rules


def test_keyword_inside_a_longer_word_does_not_exclude_the_city(catalog):
    decision = evaluate("протест у Вінниці завершився спокійно", catalog)

    assert decision.should_forward


def test_drill_wording_is_not_published(catalog):
    training = evaluate("навчальна тривога у Вінниці", catalog)
    drill = evaluate("тест у Писарівці", catalog)

    assert training.geographically_relevant
    assert training.should_forward is False
    assert training.label is Label.VINNYTSIA_RELEVANT
    assert any("training_uk" in reason for reason in training.reasons)

    assert drill.should_forward is False
    assert any("тест" in reason for reason in drill.reasons)
    assert any("Nearby Locations (тест)" in reason for reason in drill.reasons)


def test_car_service_advertisement_is_not_published(catalog):
    advertisement = """
    А ВАШЕ АВТО ВЖЕ ГОТОВЕ ДО ЗИМИ?
    заїжджайте в АТЛ!
    Вінниця, Хмельницьке шосе, 130А
    Шиномонтаж та балансування коліс
    Оплата частинами від ПриватБанку
    https://atl.ua/ua/network/vinnitsa/vinnica-hmelnickoe-shosse-130a-7
    """
    decision = evaluate(advertisement, catalog)

    assert decision.geographically_relevant
    assert "vinnytsia" in decision.location_ids
    assert decision.should_forward is False
    assert any("advert_" in reason for reason in decision.reasons)


def test_retail_advertisements_are_not_published(catalog):
    kyivstar = evaluate(
        "Вінниця, трак Домашній Інтернет Київстар вже їде до вас! "
        "вінничани зможуть завітати. На гостей чекають подарунки.",
        catalog,
    )
    family = evaluate(
        "У магазині Family стартує акція: -10% на всі товари з білими цінниками! "
        "покупку на суму від 1500 грн, гарантовані подарунки. "
        "ТЦ «Мир», вул. Келецька, 57",
        catalog,
    )
    mall = evaluate(
        "ТРЦ Small, просп. Юності, 18. Приходьте знайомитися з Домашнім Інтернетом Київстар",
        catalog,
    )

    assert kyivstar.geographically_relevant
    assert "vinnytsia" in kyivstar.location_ids
    assert kyivstar.should_forward is False
    assert any("advert_" in reason for reason in kyivstar.reasons)
    assert family.should_forward is False
    assert mall.should_forward is False
    assert any("advert_" in reason for reason in family.reasons)
    assert any("advert_" in reason for reason in mall.reasons)


def test_channel_promo_and_store_chain_are_not_published(catalog):
    channel_promo = evaluate(
        "Команда волонтерського каналу «ППО у Вінницькій області» працює цілодобово. "
        "Приєднуйтесь до каналу прямо зараз: https://t.me/vin_info_ppo "
        "Поділіться цим дописом із друзями та родичами з Вінниці та області.",
        catalog,
    )
    shchodnia = evaluate(
        "Шукайте у своєму улюбленому магазині «Щодня». "
        "Мережа магазинів «Щодня» — сімейний маркет необхідних та якісних покупок. "
        "м. Жмеринка, вул. Шевченка, 2а. м. Вінниця, вул. Замостянська, 34. "
        "http://t.me/shchodnia_beauty",
        catalog,
    )
    alert = evaluate("Шахед курсом на Вінницю. @vin_info_ppo", catalog)

    assert channel_promo.geographically_relevant
    assert "vinnytsia" in channel_promo.location_ids
    assert channel_promo.should_forward is False
    assert any("advert_" in reason for reason in channel_promo.reasons)
    assert shchodnia.should_forward is False
    assert "vinnytsia" in shchodnia.location_ids
    assert any("advert_" in reason for reason in shchodnia.reasons)
    assert alert.should_forward is True


def test_supermarket_sale_is_not_published(catalog):
    varus = evaluate(
        "У Чорну п’ятницю всі сліди ведуть до знижок. "
        "VARUS вже додали в каталог найкращі пропозиції! "
        "Більше приємних для гаманця товарів — у газеті на VARUS.UA. "
        "Заощаджуйте з акційними товарами з 26.11 до 02.12. "
        "Вінниця, проспект Коцюбинського 70, ТЦ «ПетроЦентр»",
        catalog,
    )

    assert varus.geographically_relevant
    assert "vinnytsia" in varus.location_ids
    assert varus.should_forward is False
    assert any("advert_" in reason for reason in varus.reasons)


def test_peoples_brand_vote_request_is_not_published(catalog):
    vote = evaluate(
        "Друзі, сьогодні фінальний день голосування! "
        "Тож прошу підтримати голосом професіоналів своєї справи — "
        "Адвокатський центр Жанни Грушко. "
        "Як голосувати? "
        "https://top20.ua/vn/brand/279/show.html "
        "або загугліть «Народний бренд Вінниця голосування». "
        "Оберіть 10 будь-яких підприємств серед інших номінацій. "
        "Натисніть на кнопку «завершити голосування».",
        catalog,
    )
    alert = evaluate("Шахед курсом на Вінницю", catalog)

    assert vote.geographically_relevant
    assert "vinnytsia" in vote.location_ids
    assert vote.should_forward is False
    assert any("advert_" in reason for reason in vote.reasons)
    assert alert.should_forward is True


def test_beauty_model_and_theatre_ads_are_not_published(catalog):
    beauty = evaluate(
        "ВІННИЦЯ ДІВЧАТКА, ПОТРІБНА МОДЕЛЬ 🤍\n\n"
        "для відпрацювання процедури кератин/ботокс/холодне відновлення ✨\n\n"
        "💌 усі деталі — в Direct\n\n"
        "Якщо хочеш красиве та доглянуте волосся — пиши мені 🤍\n\n"
        "inst: @diana.gloss.hair",
        catalog,
    )
    theatre = evaluate(
        "Гастролі MODERN THEATRE 🎭\n"
        "Вистави у постановці всесвітньо відомого режисера Дмитра Рачковського.\n\n"
        "✨ Неймовірна комедія “Шалений дівич-вечір” та легендарна «Конотопська відьма»\n\n"
        "📍Де?\n"
        "Вінниця, ВДПУ ім. М. Коцюбинського\n\n"
        "🎭 “Шалений дівич-вечір\n"
        "📅 Коли?\n"
        "11  грудня, 2026  |18:00|\n"
        "💰 Вартість квитків від 300 до 500 грн\n"
        "🎫 Квитки можна придбати в касі або на сайті онлайн :\n"
        "https://vinnytsia.karabas.com/shalenyy-divych-vechir-124/\n\n"
        "🎭 «Конотопська відьма»\n"
        "📅 Коли?\n"
        "18 грудня, 2026  |18:00|\n"
        "💰 Вартість квитків від 300 до 600 грн\n"
        "🎫 Квитки можна придбати в касі або на сайті онлайн:\n"
        "https://vinnytsia.karabas.com/konotops-ka-vid-ma-546/\n\n"
        "🎫 Квитки можна придбати в касі або на сайті karabas.com",
        catalog,
    )
    alert = evaluate("Шахед курсом на Вінницю", catalog)

    assert beauty.geographically_relevant
    assert "vinnytsia" in beauty.location_ids
    assert beauty.should_forward is False
    assert any("advert_" in reason for reason in beauty.reasons)
    assert theatre.geographically_relevant
    assert "vinnytsia" in theatre.location_ids
    assert theatre.should_forward is False
    assert any("advert_" in reason for reason in theatre.reasons)
    assert alert.should_forward is True


def test_road_incident_in_the_city_is_not_an_advertisement(catalog):
    decision = evaluate("ДТП на Хмельницькому шосе у Вінниці, об'їзд", catalog)

    assert decision.should_forward is True
    assert "vinnytsia" in decision.location_ids


def test_coordinates_are_not_published(catalog):
    decision = evaluate("Вінниця 49.2331, 28.4682", catalog)

    assert decision.geographically_relevant
    assert decision.should_forward is False
    assert decision.label is Label.SENSITIVE_OPERATIONAL_DETAILS
    assert "coordinate_pair" in decision.safety_hits


def test_empty_and_unknown_text_stay_unpublished(catalog):
    empty = evaluate("   ", catalog)
    unknown = evaluate("тихий вечір", catalog)

    assert empty.label is Label.UNCERTAIN
    assert unknown.label is Label.UNCERTAIN
    assert empty.should_forward is False
    assert unknown.should_forward is False


def test_channel_footer_is_not_a_vinnytsia_trigger(catalog):
    footer = "👉 Термінові новини Вінниці (https://t.me/+lmOWbg1mAnE1YWUy) 👈"

    only_footer = evaluate(footer, catalog)
    other_town = evaluate(f"Жмеринка\n{footer}", catalog)
    local_alert = evaluate(f"Реактивний Шахед на ТЯЖИЛІВ / ЧЕХОВА\n{footer}", catalog)

    assert only_footer.should_forward is False
    assert "vinnytsia" not in only_footer.location_ids
    assert other_town.should_forward is False
    assert other_town.label is Label.OTHER_REGION
    assert local_alert.should_forward is True
    assert "tiazhyliv" in local_alert.location_ids
    assert "chekhova" in local_alert.location_ids
    assert "vinnytsia" not in local_alert.location_ids


def test_ppo_channel_signature_is_not_a_vinnytsia_trigger(catalog):
    signature = "💪 Телеграм канал ППО Вінниця"
    odesa = evaluate(
        "🛵 Реактив намотує круги на півночі Одещини, до нас поки не заходить 🤷‍♂️\n\n" + signature,
        catalog,
    )
    local_alert = evaluate(f"Реактивний Шахед на ТЯЖИЛІВ\n{signature}", catalog)

    assert odesa.should_forward is False
    assert "vinnytsia" not in odesa.location_ids
    assert local_alert.should_forward is True
    assert "tiazhyliv" in local_alert.location_ids
    assert "vinnytsia" not in local_alert.location_ids


def test_ppo_vinnytsia_channel_promos_are_not_published(catalog):
    subscribe = evaluate(
        "🔴 Підписуйтесь на ППО ВІННИЦЯ\n\n"
        "ППО ВІННИЦЯ - це єдиний вінницький канал, який ЦІЛОДОБОВО та ТОЧНО "
        "повідомляє про рух Шахедів в області.\n\n"
        "Джерело: @vinnytsiarealll",
        catalog,
    )
    round_the_clock = evaluate(
        "🔴 🙂🤫🥲😣 Єдиний канал, який ЦІЛОДОБОВО повідомляє про рух Шахедів "
        "в області 👉 ППО Вінниця\n\n"
        "Джерело: @vinnytsiarealll",
        catalog,
    )
    local_alert = evaluate(
        "Шахед курсом на Вінницю\n💪 Телеграм канал ППО Вінниця",
        catalog,
    )

    assert subscribe.should_forward is False
    assert any("advert_" in reason for reason in subscribe.reasons)
    assert round_the_clock.should_forward is False
    assert any(
        "advert_" in reason or "No configured Vinnytsia" in reason
        for reason in round_the_clock.reasons
    )
    assert "vinnytsia" not in round_the_clock.location_ids
    assert local_alert.should_forward is True
    assert "vinnytsia" in local_alert.location_ids


def test_the_same_text_always_gets_the_same_decision(catalog):
    text = "У Вінниці перебувайте в безпечному місці"
    assert evaluate(text, catalog) == evaluate(text, catalog)
