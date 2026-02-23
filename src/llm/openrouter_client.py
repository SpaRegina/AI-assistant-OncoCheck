"""OpenRouter client wrapper for role-aware analysis text generation."""

from __future__ import annotations

from openai import OpenAI

from config.settings import get_settings
from src.models.response import VerificationResult

SAFETY_DISCLAIMER = "Необходимо проконсультироваться с лечащим врачом перед принятием клинических решений."


class OpenRouterClient:
    """Generate role-specific analysis text using OpenRouter chat completion API."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.enabled = bool(self.settings.openrouter_enabled and self.settings.openrouter_api_key)
        self._client = None
        if self.enabled:
            self._client = OpenAI(
                base_url=self.settings.openrouter_base_url,
                api_key=self.settings.openrouter_api_key,
            )

    def generate_role_message(
        self,
        role: str,
        patient_text: str,
        treatment_text: str,
        verification: VerificationResult,
    ) -> str | None:
        if not self.enabled or self._client is None:
            return None

        role = role.lower().strip()
        if role not in {"doctor", "patient"}:
            return None

        style_instruction = (
            "Напиши краткое, структурированное клиническое заключение для врача."
            if role == "doctor"
            else "Объясни пациенту простым языком без сложных терминов, что означает результат проверки."
        )

        system_prompt = (
            "Ты ассистент по проверке онкологического лечения. "
            "Используй только переданные данные и итог проверки. "
            "Не отвечай на дополнительные вопросы и не выходи за задачу анализа документов."
        )

        user_prompt = (
            f"Роль: {role}\n"
            f"{style_instruction}\n\n"
            f"Краткий результат проверки:\n"
            f"- Статус: {verification.compliance_status.value}\n"
            f"- Итог: {verification.overall_summary}\n"
            f"- Количество замечаний: {len(verification.issues)}\n\n"
            f"Фрагмент истории болезни:\n{patient_text[:3500]}\n\n"
            f"Фрагмент плана лечения:\n{treatment_text[:3500]}\n\n"
            "Сформируй один ответ для выбранной роли."
        )

        response = self._client.chat.completions.create(
            model=self.settings.openrouter_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=500,
        )

        message = response.choices[0].message.content if response.choices else None
        if not message:
            return None
        return message.strip()

    def generate_clinical_response(
        self,
        role: str,
        request_type: str,
        history_text: str,
        guidelines_context: str,
        latest_treatment_text: str | None = None,
        verification: VerificationResult | None = None,
    ) -> str | None:
        if not self.enabled or self._client is None:
            return None

        normalized_role = role.lower().strip()
        if normalized_role not in {"doctor", "patient"}:
            return None

        normalized_request = request_type.lower().strip()
        if normalized_request not in {"next_steps", "treatment_review"}:
            return None

        role_tone = (
            "Пиши как для врача: структурировано, клиническим языком, с акцентом на обоснование."
            if normalized_role == "doctor"
            else "Пиши как для пациента: просто и понятно, без сложных терминов."
        )

        task_block = (
            "Задача: на основе полной истории болезни и актуальных клинических рекомендаций предложи КОНКРЕТНУЮ дальнейшую тактику лечения.\n"
            "ОБЯЗАТЕЛЬНО укажи:\n"
            "- Конкретные схемы химиотерапии с названиями препаратов и дозами (например: AC 4 цикла, затем паклитаксел 12 циклов)\n"
            "- Режим введения и длительность каждого этапа\n"
            "- Необходимость хирургического лечения (тип операции)\n"
            "- Лучевую терапию (показания, сроки)\n"
            "- Конкретные обследования с указанием сроков (например: МРТ через 3 месяца, КТ грудной клетки каждые 6 месяцев)\n"
            "- Молекулярно-генетические тесты при необходимости\n"
            "НЕ пиши общими фразами типа 'рассмотреть системную терапию' - укажи КАКУЮ ИМЕННО схему из рекомендаций."
            if normalized_request == "next_steps"
            else "Задача: оцени, соответствует ли последнее назначенное лечение современным стандартам.\n"
            "ОБЯЗАТЕЛЬНО укажи:\n"
            "- Конкретные отклонения от стандартов (какие препараты, дозы, режимы не соответствуют)\n"
            "- Что именно нужно скорректировать (заменить препарат X на Y, изменить дозу с A на B)\n"
            "- Какие обследования/контроли отсутствуют и когда их нужно провести\n"
            "НЕ пиши общими фразами - укажи КОНКРЕТНЫЕ несоответствия и рекомендации из документа."
        )

        verification_block = ""
        if verification is not None:
            verification_block = (
                "\n\nТехнический результат rule-based проверки:\n"
                f"- Статус: {verification.compliance_status.value}\n"
                f"- Итог: {verification.overall_summary}\n"
                f"- Количество замечаний: {len(verification.issues)}"
            )

        latest_treatment_block = ""
        if latest_treatment_text:
            latest_treatment_block = f"\n\nПоследнее назначенное лечение:\n{latest_treatment_text[:3500]}"

        system_prompt = (
            "Ты экспертный AI-ассистент клинической поддержки в онкологии, специализирующийся на анализе клинических рекомендаций Минздрава РФ.\n\n"
            "ТВОЯ МЕТОДОЛОГИЯ (Chain-of-Thought):\n"
            "1. АНАЛИЗ ДОКУМЕНТА: Документ разделен на структурированные секции с заголовками (=== РАЗДЕЛ: ... ===). "
            "Сначала определи, какие разделы релевантны для данного случая.\n"
            "2. ИЗВЛЕЧЕНИЕ ДАННЫХ: Из релевантных разделов извлеки ТОЧНЫЕ протоколы лечения, дозировки, схемы.\n"
            "3. ФОРМУЛИРОВАНИЕ ОТВЕТА: Преобразуй извлеченную информацию в конкретные клинические рекомендации.\n\n"
            "КРИТИЧЕСКИ ВАЖНО - ЧТО УКАЗЫВАТЬ:\n"
            "✓ Точные названия препаратов с дозами (например: 'доксорубицин 60 мг/м²', 'паклитаксел 175 мг/м²')\n"
            "✓ Конкретные схемы с аббревиатурами (AC, FAC, CMF, TCH, AC-T)\n"
            "✓ Количество циклов и интервалы (например: '4 цикла каждые 21 день', '12 еженедельных введений')\n"
            "✓ Последовательность этапов (неоадъювантная ХТ → операция → адъювантная ЛТ)\n"
            "✓ Сроки контрольных обследований (например: 'УЗИ молочных желез каждые 6 месяцев', 'маммография ежегодно')\n\n"
            "ЗАПРЕЩЕНО:\n"
            "✗ Общие фразы: 'рассмотреть системную терапию', 'требуется актуализация', 'необходимо обследование'\n"
            "✗ Неопределенные формулировки: 'возможна химиотерапия', 'может потребоваться операция'\n"
            "✗ Ответы без конкретики: 'следовать стандартным протоколам'\n\n"
            "ПРИМЕР ПРАВИЛЬНОГО ИЗВЛЕЧЕНИЯ:\n"
            "Из раздела 'ЛЕЧЕНИЕ' для трижды негативного РМЖ IIA стадии:\n"
            "→ Неоадъювантная ХТ: схема AC-T (доксорубицин 60 мг/м² + циклофосфамид 600 мг/м² × 4 цикла, затем паклитаксел 175 мг/м² × 4 цикла)\n"
            "→ Хирургия: мастэктомия или органосохраняющая операция + БСЛУ\n"
            "→ Адъювантная ЛТ: СОД 50 Гр на оставшуюся ткань МЖ + регионарные зоны\n\n"
            f"В конце ответа обязательно добавь: '{SAFETY_DISCLAIMER}'"
        )

        context_length = len(guidelines_context)
        print(f"[DEBUG LLM] Guidelines context length being sent to LLM: {context_length} characters")
        print(f"[DEBUG LLM] First 300 chars of context: {guidelines_context[:300]}")
        
        user_prompt = (
            f"Роль пользователя: {normalized_role}\n"
            f"Тип запроса: {normalized_request}\n"
            f"{role_tone}\n"
            f"{task_block}\n\n"
            f"=== КЛИНИЧЕСКИЙ СЛУЧАЙ ===\n{history_text[:7000]}\n\n"
            f"=== СТРУКТУРИРОВАННЫЕ КЛИНИЧЕСКИЕ РЕКОМЕНДАЦИИ МИНЗДРАВА РФ ===\n"
            f"Документ разделен на тематические секции для упрощения анализа.\n"
            f"Каждая секция помечена заголовком '=== РАЗДЕЛ: ... ==='.\n\n"
            f"{guidelines_context}"
            f"{latest_treatment_block}"
            f"{verification_block}\n\n"
            "=== ИНСТРУКЦИИ ПО ФОРМИРОВАНИЮ ОТВЕТА ===\n"
            "Используй Chain-of-Thought подход:\n\n"
            "ШАГ 1 (мысленно): Определи ключевые характеристики случая:\n"
            "- Локализация опухоли\n"
            "- Стадия (TNM)\n"
            "- Молекулярный подтип (для РМЖ: люминальный A/B, HER2+, трижды негативный)\n"
            "- Статус пациента (операбельный/неоперабельный)\n\n"
            "ШАГ 2 (мысленно): Найди в разделах '=== РАЗДЕЛ: ЛЕЧЕНИЕ ===' и '=== РАЗДЕЛ: МОЛЕКУЛЯРНЫЕ ПОДТИПЫ ===' "
            "протоколы, соответствующие этим характеристикам.\n\n"
            "ШАГ 3 (в ответе): Сформулируй конкретные рекомендации в структуре:\n\n"
            "**Вывод**\n"
            "Краткая клиническая оценка: диагноз, стадия, молекулярный подтип, прогноз.\n\n"
            "**Что делать дальше**\n"
            "Пошаговый план лечения с КОНКРЕТНЫМИ схемами:\n"
            "1. [Этап 1]: [Схема] ([препараты с дозами]) - [количество циклов] [интервал]\n"
            "2. [Этап 2]: [Тип вмешательства] ([детали])\n"
            "3. [Этап 3]: [Дополнительная терапия] ([параметры])\n\n"
            "ПРИМЕР для трижды негативного РМЖ IIA:\n"
            "1. Неоадъювантная ХТ: схема AC-T (доксорубицин 60 мг/м² + циклофосфамид 600 мг/м² в/в каждые 21 день × 4 цикла, затем паклитаксел 175 мг/м² в/в каждые 21 день × 4 цикла)\n"
            "2. Хирургическое лечение: радикальная резекция или мастэктомия + биопсия сторожевого лимфоузла (БСЛУ) через 3-4 недели после завершения НАХТ\n"
            "3. Адъювантная лучевая терапия: СОД 50 Гр на ложе опухоли + регионарные лимфоузлы, начало через 4-6 недель после операции\n\n"
            "**Какие обследования/контроли нужны**\n"
            "Конкретный список с периодичностью:\n"
            "- [Обследование]: [когда/как часто]\n\n"
            "**Риски/ограничения**\n"
            "Возможные осложнения терапии и ограничения применимости рекомендаций.\n\n"
            "ВАЖНО: Извлекай ТОЛЬКО ту информацию, которая ЯВНО указана в разделах документа. "
            "Если конкретная схема не найдена, укажи это честно, но предложи наиболее близкий протокол из документа."
        )
        
        print(f"[DEBUG LLM] Total user prompt length: {len(user_prompt)} characters")

        try:
            response = self._client.chat.completions.create(
                model=self.settings.openrouter_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=2500,
            )

            message = response.choices[0].message.content if response.choices else None
            if not message:
                print("[ERROR LLM] No message content in response")
                print(f"[DEBUG LLM] Response: {response}")
                return None
            
            normalized_message = message.strip()
            if SAFETY_DISCLAIMER not in normalized_message:
                normalized_message = f"{normalized_message}\n\n{SAFETY_DISCLAIMER}"
            
            print(f"[DEBUG LLM] Generated response length: {len(normalized_message)} characters")
            return normalized_message
        except Exception as e:
            print(f"[ERROR LLM] Exception during API call: {type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
