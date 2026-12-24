"""Phase 4b detectors. Snippets are Portuguese legislative sentences. Not a score gate."""

from datetime import date

from legiaudit.detect.consolidation import consolidation_findings
from legiaudit.detect.dates import (
    CORPUS_AS_OF,
    add_days,
    add_years,
    period_expired,
    vacatio_day,
)
from legiaudit.detect.stale import repealed_act_ids, stale_findings
from legiaudit.detect.temporal import temporal_findings


def test_corpus_as_of_and_vacatio_arithmetic():
    assert CORPUS_AS_OF == date(2026, 12, 17)
    publication = date(2024, 3, 1)
    assert vacatio_day(publication, next_day=True) == date(2024, 3, 2)
    assert add_days(publication, 30) == date(2024, 3, 31)
    assert vacatio_day(publication, days=30) == date(2024, 3, 31)
    assert add_years(date(2018, 1, 1), 5) == date(2023, 1, 1)
    assert period_expired(date(2015, 12, 31), CORPUS_AS_OF)
    assert not period_expired(date(2026, 12, 17), CORPUS_AS_OF)
    assert not period_expired(date(2027, 1, 1), CORPUS_AS_OF)


def test_pending_repeal_future_date_and_relation():
    act = _act(
        "eli/dec-lei/1/2024/p",
        [
            _article(
                "dec__art_4",
                "4",
                "O regime caduca em 1 de janeiro de 2028.",
            )
        ],
        publication="2024-06-01",
    )
    found = temporal_findings(act, [], "sha")
    assert [item.taxonomy_class.value for item in found] == ["pending_repeal"]
    assert "2026-12-17" in found[0].evidence.absence_proof

    scheduled = _act(
        "eli/dec-lei/2/2024/p",
        [_article("dec__art_2", "2", "Texto vigente.")],
    )
    relations = [
        {
            "type": "repeals",
            "target_canonical_id": "eli/dec-lei/2/2024/p",
            "effective_date": "2027-01-01",
            "affected_label": "artigo 2.º",
        }
    ]
    pending = temporal_findings(scheduled, relations, "sha")
    assert pending[0].taxonomy_class.value == "pending_repeal"
    assert pending[0].reference_status.value == "pending_repeal"


def test_entry_before_publication_conflict_and_missing_article():
    early = _act(
        "eli/dec-lei/3/2024/p",
        [
            _article(
                "dec__art_8",
                "8",
                "O presente decreto-lei entra em vigor em 1 de janeiro de 2020.",
            )
        ],
        publication="2024-05-02",
    )
    found = temporal_findings(early, [], "sha")
    assert found[0].taxonomy_class.value == "entry_into_force"
    assert "before publication" in found[0].evidence.absence_proof

    clash = _act(
        "eli/dec-lei/4/2024/p",
        [
            _article(
                "dec__art_9",
                "9",
                "O presente decreto-lei entra em vigor no dia seguinte ao da sua publicação, em 1 de junho de 2024.",
            )
        ],
        publication="2024-05-02",
    )
    clash_rows = temporal_findings(clash, [], "sha")
    assert any("vacatio" in item.evidence.absence_proof for item in clash_rows)

    missing = _act(
        "eli/lei/5/2020/p",
        [
            _article(
                "dec__art_1",
                "1",
                "O artigo 40.º entra em vigor no dia seguinte ao da publicação.",
            )
        ],
        publication="2020-01-10",
    )
    missing_rows = temporal_findings(missing, [], "sha")
    assert any("40" in item.evidence.absence_proof for item in missing_rows)

    retro = _act(
        "eli/dec-lei/6/2024/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O presente decreto-lei entra em vigor no dia seguinte ao da sua publicação, "
                "produzindo efeitos a 1 de janeiro de 2024.",
            )
        ],
        publication="2024-05-02",
    )
    assert temporal_findings(retro, [], "sha") == []


def test_entry_ignores_vigencia_end_split_rules_and_inserted_wording():
    until = _act(
        "eli/dec-lei/9/2022/p",
        [
            _article(
                "dec__art_15",
                "15",
                "O presente decreto-lei entra em vigor no dia seguinte ao da sua publicação "
                "e vigora até 31 de dezembro de 2023.",
            )
        ],
        publication="2022-05-14",
    )
    assert temporal_findings(until, [], "sha") == []

    split = _act(
        "eli/lei/10/2017/p",
        [
            _article(
                "dec__art_20",
                "20",
                "A presente lei entra em vigor em 1 de janeiro de 2018, com exceção do artigo 2.º, "
                "que entra em vigor no dia seguinte ao da sua publicação.",
            )
        ],
        publication="2017-12-29",
    )
    assert all("vacatio" not in item.evidence.absence_proof for item in temporal_findings(split, [], "sha"))

    inserted = _act(
        "eli/dec-lei/11/1996/p",
        [
            _article(
                "dec__art_1",
                "1",
                "O artigo 30.º passa a ter a seguinte redação: "
                "«O presente diploma entra em vigor no dia 1 de janeiro de 1996.»",
            )
        ],
        publication="1996-04-11",
    )
    assert temporal_findings(inserted, [], "sha") == []

    annex = _act(
        "eli/lei/51/2018/p",
        [
            _article(
                "anx__art_92",
                "92",
                "A presente lei entra em vigor em 1 de janeiro de 2014.",
            )
        ],
        publication="2018-08-16",
    )
    assert temporal_findings(annex, [], "sha") == []


def test_spent_transitional_and_ebf_five_years():
    spent = _act(
        "eli/dec-lei/7/2014/p",
        [
            _article(
                "dec__art_3",
                "3",
                "Durante o regime transitório, o apoio é devido até 31 de dezembro de 2015.",
                epigrafe="Norma transitória",
            )
        ],
    )
    found = temporal_findings(spent, [], "sha")
    assert found[0].taxonomy_class.value == "spent_transitional"
    assert "2015-12-31" in found[0].evidence.absence_proof

    recurring = _act(
        "eli/dec-lei/8/2014/p",
        [
            _article(
                "dec__art_3",
                "3",
                "No regime transitório, o prazo conta-se até 31 de dezembro de cada ano.",
                epigrafe="Norma transitória",
            )
        ],
    )
    assert temporal_findings(recurring, [], "sha") == []

    ebf = _act(
        "eli/dec-lei/9/2018/p",
        [
            _article(
                "anx__art_20",
                "20",
                "O benefício tem a vigência de cinco anos a contar de 1 de janeiro de 2018, "
                "nos termos do artigo 3.º do Estatuto dos Benefícios Fiscais.",
            )
        ],
        title="Benefício fiscal",
    )
    ebf_rows = temporal_findings(ebf, [], "sha")
    assert ebf_rows[0].taxonomy_class.value == "spent_transitional"
    assert "2023-01-01" in ebf_rows[0].evidence.absence_proof

    quoted = _act(
        "eli/lei/3/2000/p",
        [
            _article(
                "dec__art_4",
                "4",
                "Disposição transitória. O artigo 9.º passa a ter a seguinte redação: "
                "«O regime anterior aplica-se até 31 de dezembro de 1999.»",
                epigrafe="Norma transitória",
            )
        ],
    )
    assert temporal_findings(quoted, [], "sha") == []

    budget = _act(
        "eli/lei/3/2000/p",
        [
            _article(
                "anx__art_9",
                "9",
                "O artigo 9.º, sob a epígrafe «Disposição transitória», passa a ter a seguinte redação: "
                "«O regime anterior mantém-se.» "
                "Os declarantes que exerceram funções até 31 de dezembro de 1999 pedem a inscrição.",
                epigrafe="Outras disposições",
            )
        ],
    )
    assert temporal_findings(budget, [], "sha") == []

    repeal = _act(
        "eli/lei/6/2006/p",
        [
            _article(
                "dec__art_2",
                "2",
                "Regime transitório. São revogados os diplomas seguintes, "
                "incluindo o regime que vigorou até 31 de dezembro de 2001.",
                epigrafe="Norma transitória",
            )
        ],
    )
    assert temporal_findings(repeal, [], "sha") == []


def test_repeal_of_a_number_does_not_remove_the_article():
    source = _act(
        "eli/lei/8/2024/p",
        [_article("dec__art_2", "2", "São revogados o n.º 7 do artigo 13.º da Lei n.º 7/2007.")],
    )
    target = "eli/lei/7/2007/p"
    catalogue = {
        target: [
            {
                "number": "13",
                "suffix": None,
                "state": "in_force",
                "norm": "o artigo 13 regula o pedido",
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    outgoing = [{"type": "repeals", "target_canonical_id": target, "affected_label": "13"}]
    assert consolidation_findings(source, outgoing, [], catalogue, "sha") == []


def test_wording_compares_only_the_body_under_its_own_heading():
    source = _act(
        "eli/lei/4/2018/p",
        [
            _article(
                "dec__art_2",
                "2",
                "Os artigos 5.º e 6.º passam a ter a seguinte redação: "
                "«Artigo 5.º\nA taxa nova é devida pela emissão do título pedido. "
                "Artigo 6.º\nO prazo de validade do título emitido é de cinco anos completos.»",
            )
        ],
    )
    target = "eli/lei/9/2010/p"
    catalogue = {
        target: [
            {
                "number": "5",
                "suffix": None,
                "state": "in_force",
                "norm": "a taxa nova e devida pela emissao do titulo pedido",
                "norm_truncated": False,
                "epigrafe": "",
            },
            {
                "number": "6",
                "suffix": None,
                "state": "in_force",
                "norm": "o prazo de validade do titulo emitido e de cinco anos completos",
                "norm_truncated": False,
                "epigrafe": "",
            },
        ]
    }
    outgoing = [
        {"type": "amends", "target_canonical_id": target, "affected_label": "5"},
        {"type": "amends", "target_canonical_id": target, "affected_label": "6"},
    ]
    assert consolidation_findings(source, outgoing, [], catalogue, "sha") == []
    catalogue[target][0]["norm"] = "a taxa antiga permanece devida"
    found = consolidation_findings(source, outgoing, [], catalogue, "sha")
    assert [item.taxonomy_class.value for item in found] == ["consolidation_wording"]
    assert "cinco anos" not in found[0].quote

    # ``Artigo 14.`` without the ordinal still ends the previous article.
    bare = _act(
        "eli/port/8/2025/p",
        [
            _article(
                "dec__art_4",
                "4",
                "Os artigos 13.º e 14.º passam a ter a seguinte redação: "
                "«Artigo 13.º\nOs beneficiários cumprem as condições de elegibilidade do apoio. "
                "Artigo 14.\nA formação pode ser substituída pelo contrato de assistência técnica.»",
            )
        ],
    )
    bare_target = "eli/port/9/2024/p"
    bare_catalogue = {
        bare_target: [
            {
                "number": "13",
                "suffix": None,
                "state": "in_force",
                "norm": "os beneficiarios cumprem as condicoes de elegibilidade do apoio",
                "norm_truncated": False,
                "epigrafe": "",
            },
            {
                "number": "14",
                "suffix": None,
                "state": "in_force",
                "norm": "a formacao pode ser substituida pelo contrato de assistencia tecnica",
                "norm_truncated": False,
                "epigrafe": "",
            },
        ]
    }
    bare_out = [
        {"type": "amends", "target_canonical_id": bare_target, "affected_label": "13"},
        {"type": "amends", "target_canonical_id": bare_target, "affected_label": "14"},
    ]
    assert consolidation_findings(bare, bare_out, [], bare_catalogue, "sha") == []

    # ``2020. O pagamento`` is the next sentence, not an ordinal ``81.o``.
    year = _act(
        "eli/dec-lei/8/2021/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O artigo 35.º-V passa a ter a seguinte redação: "
                "«Artigo 35.º-V\n"
                "No ano de 2022 os serviços procedem à revisão anual das declarações. "
                "O pagamento de contribuições resultante da revisão anual é considerado fora do prazo.»",
            )
        ],
    )
    year_target = "eli/dec-lei/10/2020/p"
    year_catalogue = {
        year_target: [
            {
                "number": "35",
                "suffix": "V",
                "state": "in_force",
                "norm": (
                    "no ano de 2022 os servicos procedem a revisao anual das declaracoes. "
                    "o pagamento de contribuicoes resultante da revisao anual e considerado fora do prazo"
                ),
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    year_out = [{"type": "amends", "target_canonical_id": year_target, "affected_label": "35-V"}]
    assert consolidation_findings(year, year_out, [], year_catalogue, "sha") == []

    nested = _act(
        "eli/lei/45/2024/p",
        [
            _article(
                "dec__art_3",
                "3",
                "O artigo 108.º passa a ter a seguinte redação: "
                "«Artigo 108.º\n"
                "São recolhidos os dados pessoais dos sujeitos do registo predial. "
                "O artigo 68.º do Código do Notariado passa a ter a seguinte redação: "
                "«Artigo 68.º\n"
                "O notário lavra o instrumento conforme a vontade das partes interessadas.»",
            )
        ],
    )
    nested_target = "eli/dec-lei/224/1984/p"
    nested_catalogue = {
        nested_target: [
            {
                "number": "108",
                "suffix": None,
                "state": "in_force",
                "norm": "sao recolhidos os dados pessoais dos sujeitos do registo predial",
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    nested_out = [{"type": "amends", "target_canonical_id": nested_target, "affected_label": "108"}]
    assert consolidation_findings(nested, nested_out, [], nested_catalogue, "sha") == []

    shifted = _act(
        "eli/rgt/2/2023/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O artigo 140.º passa a ter a seguinte redação: "
                "«Artigo 140.º\nConsultas públicas\n"
                "1 - Todas as iniciativas legislativas são objeto de consulta pública no sítio da Assembleia.»",
            )
        ],
    )
    shifted_target = "eli/rgt/1/2020/p"
    shifted_catalogue = {
        shifted_target: [
            {
                "number": "140",
                "suffix": None,
                "state": "in_force",
                "norm": "se ate metade do prazo a comissao aprecia os projetos em conjunto",
                "norm_truncated": False,
                "epigrafe": "Projetos ou propostas sobre matérias idênticas",
            }
        ]
    }
    shifted_out = [{"type": "amends", "target_canonical_id": shifted_target, "affected_label": "140"}]
    assert consolidation_findings(shifted, shifted_out, [], shifted_catalogue, "sha") == []

    other_act = _act(
        "eli/lei/8/2017/p",
        [
            _article(
                "dec__art_4",
                "4",
                "O artigo 3.º do Decreto-Lei n.º 442-A/88, de 30 de novembro, passa a ter a seguinte redação: "
                "«Artigo 3.º\nOs rendimentos da categoria A ficam sujeitos a retenção na fonte a título definitivo.»",
            )
        ],
    )
    wrong_target = "eli/dec-lei/26/1999/p"
    wrong_catalogue = {
        wrong_target: [
            {
                "number": "3",
                "suffix": None,
                "state": "in_force",
                "norm": "consideram-se vales sociais os titulos que incorporem o direito a prestacao",
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    wrong_out = [{"type": "amends", "target_canonical_id": wrong_target, "affected_label": "3"}]
    assert consolidation_findings(other_act, wrong_out, [], wrong_catalogue, "sha") == []


def test_wording_ignores_a_later_amendment_and_a_number_marker():
    source = _act(
        "eli/lei/3/2018/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O artigo 15.º passa a ter a seguinte redação: "
                "«Artigo 15.º\n1 - O acesso à atividade é realizado mediante registo prévio das entidades gestoras.»",
            )
        ],
        publication="2018-01-01",
    )
    target = "eli/lei/102/2015/p"
    catalogue = {
        target: [
            {
                "number": "15",
                "suffix": None,
                "state": "in_force",
                "norm": "o acesso a atividade e realizado mediante registo previo das entidades gestoras",
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    outgoing = [{"type": "amends", "target_canonical_id": target, "affected_label": "15"}]
    assert consolidation_findings(source, outgoing, [], catalogue, "sha") == []
    later = {
        target: [
            {
                "type": "amends",
                "target_canonical_id": target,
                "affected_label": "15",
                "publication_date": "2020-01-01",
            }
        ]
    }
    catalogue[target][0]["norm"] = "texto posterior diferente do acesso a atividade"
    found = consolidation_findings(source, outgoing, [], catalogue, "sha", relations_by_target=later)
    assert found == []


def test_consolidation_suffix_relation_does_not_match_the_bare_article():
    source = _act(
        "eli/dec-lei/10/2024/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O artigo 5.º passa a ter a seguinte redação: "
                "«A taxa é devida pela emissão do título novo.»",
            )
        ],
    )
    target = "eli/dec-lei/11/2020/p"
    catalogue = {
        target: [
            {
                "number": "5",
                "suffix": None,
                "state": "in_force",
                "norm": "a taxa antiga permanece",
                "norm_truncated": False,
                "epigrafe": "",
            }
        ]
    }
    outgoing = [
        {"type": "amends", "target_canonical_id": target, "affected_label": "artigo 5.º-A"}
    ]
    found = consolidation_findings(source, outgoing, [], catalogue, "sha")
    assert found == []


def test_consolidation_wording_addition_repeal_rectification_and_republication():
    source = _act(
        "eli/dec-lei/10/2024/p",
        [
            _article(
                "dec__art_2",
                "2",
                "O artigo 5.º passa a ter a seguinte redação: "
                "«Artigo 5.º Objeto. A taxa é devida pela emissão do título.» "
                "É aditado o artigo 9.º-A. "
                "É revogado o artigo 4.º. "
                "Onde se lê «taxa anual de um por cento», deve ler-se «taxa anual de dois por cento».",
            )
        ],
    )
    target = "eli/dec-lei/11/2020/p"
    catalogue = {
        target: [
            {
                "number": "5",
                "suffix": None,
                "state": "in_force",
                "norm": "artigo 5 objeto a taxa antiga permanece devida pela emissao",
                "norm_truncated": False,
                "epigrafe": "Objeto",
            },
            {
                "number": "4",
                "suffix": None,
                "state": "in_force",
                "norm": "o artigo 4 continua a regular o pedido",
                "norm_truncated": False,
                "epigrafe": "",
            },
            {
                "number": "3",
                "suffix": None,
                "state": "in_force",
                "norm": "a taxa anual de um por cento incide sobre a base",
                "norm_truncated": False,
                "epigrafe": "",
            },
        ]
    }
    outgoing = [
        {"type": "amends", "target_canonical_id": target, "affected_label": "artigo 5.º"},
        {"type": "amends", "target_canonical_id": target, "affected_label": "artigo 9.º-A"},
        {"type": "repeals", "target_canonical_id": target, "affected_label": "artigo 4.º"},
        {"type": "rectifies", "target_canonical_id": target, "affected_label": "artigo 3.º"},
    ]
    incoming = [
        {
            "id": "rel-1",
            "type": "republishes",
            "source_label": "Lei n.º 1/2026",
            "publication_date": "2026-06-01",
            "target_canonical_id": source["canonical_id"],
        }
    ]
    source["consolidation_date"] = "2024-01-01"
    found = consolidation_findings(source, outgoing, incoming, catalogue, "sha")
    classes = {item.taxonomy_class.value for item in found}
    assert "consolidation_wording" in classes
    assert "consolidation_added_absent" in classes
    assert "consolidation_repeal_present" in classes
    assert "rectification_not_applied" in classes
    assert "republication_newer" in classes


def test_stale_currency_extinct_body_and_repealed_act_without_double_counting():
    act = _act(
        "eli/dec-lei/12/1990/p",
        [
            _article("dec__art_2", "2", "A coima é de 50 000 escudos."),
            _article("dec__art_3", "3", "Compete ao Instituto de Seguros de Portugal autorizar a apólice."),
        ],
    )
    found = stale_findings(act, [], set(), set(), "sha")
    classes = {item.taxonomy_class.value for item in found}
    assert "obsolete_currency" in classes
    quoted_currency = _act(
        "eli/lei/8/1998/p",
        [
            _article(
                "dec__art_1",
                "1",
                "O artigo 4.º passa a ter a seguinte redação: «A coima é de 50 000 escudos.»",
            )
        ],
    )
    assert all(
        item.taxonomy_class.value != "obsolete_currency"
        for item in stale_findings(quoted_currency, [], set(), set(), "sha")
    )
    repeal_currency = _act(
        "eli/dec-lei/32/2018/p",
        [
            _article(
                "dec__art_3",
                "3",
                "Consideram-se revogados os seguintes diplomas: "
                "a) O Decreto-Lei n.º 1/75, que autoriza a despesa de 12000 contos.",
            )
        ],
    )
    assert all(
        item.taxonomy_class.value != "obsolete_currency"
        for item in stale_findings(repeal_currency, [], set(), set(), "sha")
    )
    # The curated list is loaded from config. The unit sentence is checked when the name is configured.
    assert all(item.taxonomy_class.value != "extinct_body" or "Instituto" in item.quote for item in found)

    repealed = {"eli/port/1/2000/p"}
    ref = {
        "raw": "artigo 2.º da Portaria n.º 1/2000",
        "start": 0,
        "end": 20,
        "source_eId": "dec__art_3",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": [{"article": "2"}]},
    }
    stale = stale_findings(act, [ref], set(), repealed, "sha")
    assert any(item.taxonomy_class.value == "stale_reference" for item in stale)
    already = {("dec__art_3", 0, 20)}
    again = stale_findings(act, [ref], already, repealed, "sha")
    assert all(item.taxonomy_class.value != "stale_reference" for item in again)

    relations = {
        "eli/port/1/2000/p": [
            {"type": "repeals", "affected_label": "diploma", "target_canonical_id": "eli/port/1/2000/p"}
        ]
    }
    assert repealed_act_ids(relations) == {"eli/port/1/2000/p"}
    empty = {
        "eli/port/2/2000/p": [
            {"type": "repeals", "affected_label": "", "target_canonical_id": "eli/port/2/2000/p"}
        ]
    }
    assert repealed_act_ids(empty) == set()
    self_ref = {
        "raw": "presente decreto-lei",
        "start": 0,
        "end": 10,
        "source_eId": "dec__art_3",
        "structure": {"target_act": "this", "selectors": []},
    }
    assert all(
        item.taxonomy_class.value != "stale_reference"
        for item in stale_findings(act, [self_ref], set(), {act["canonical_id"]}, "sha")
    )
    historic = {
        "raw": "Decreto-Lei n.º 1/2000",
        "start": 0,
        "end": 12,
        "source_eId": "dec__art_3",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
    }
    historic_act = _act(
        "eli/dec-lei/12/1990/p",
        [_article("dec__art_3", "3", "É revogado o Decreto-Lei n.º 1/2000.")],
    )
    assert all(
        item.taxonomy_class.value != "stale_reference"
        for item in stale_findings(historic_act, [historic], set(), repealed, "sha")
    )
    saving_act = _act(
        "eli/dec-lei/12/1990/p",
        [
            _article(
                "dec__art_3",
                "3",
                "Sem prejuízo do Decreto-Lei n.º 1/2000, o pedido segue o regime novo.",
            )
        ],
    )
    saving_ref = {
        "raw": "Decreto-Lei n.º 1/2000",
        "start": 16,
        "end": 38,
        "source_eId": "dec__art_3",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
    }
    assert all(
        item.taxonomy_class.value != "stale_reference"
        for item in stale_findings(saving_act, [saving_ref], set(), repealed, "sha")
    )
    approval_act = _act(
        "eli/dec-lei/12/1990/p",
        [
            _article(
                "dec__art_3",
                "3",
                "Aplica-se o Código do Trabalho, aprovado pelo Decreto-Lei n.º 1/2000.",
            )
        ],
    )
    approval_ref = {
        "raw": "Decreto-Lei n.º 1/2000",
        "start": 48,
        "end": 70,
        "source_eId": "dec__art_3",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
    }
    assert all(
        item.taxonomy_class.value != "stale_reference"
        for item in stale_findings(approval_act, [approval_ref], set(), repealed, "sha")
    )
    amending_cite = _act(
        "eli/lei/9/2019/p",
        [
            _article(
                "dec__art_1",
                "1",
                "A presente lei procede à primeira alteração ao Decreto-Lei n.º 1/2000.",
            )
        ],
    )
    amending_ref = {
        "raw": "Decreto-Lei n.º 1/2000",
        "start": 46,
        "end": 68,
        "source_eId": "dec__art_1",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
    }
    assert all(
        item.taxonomy_class.value != "stale_reference"
        for item in stale_findings(amending_cite, [amending_ref], set(), repealed, "sha")
    )
    historical_cases = [
        (
            "No Decreto-Lei n.º 1/2000, com as alterações que lhe foram posteriormente introduzidas, o prémio é bruto.",
            "Decreto-Lei n.º 1/2000",
        ),
        (
            "A diretiva revoga a Portaria n.º 1/2000 e o regime anterior.",
            "Portaria n.º 1/2000",
        ),
        (
            "Aplica-se o regime aprovado em anexo à Portaria n.º 1/2000.",
            "Portaria n.º 1/2000",
        ),
        (
            "A Portaria n.º 1/2000 é republicada em anexo.",
            "Portaria n.º 1/2000",
        ),
        (
            "O fundo foi criado pelo Decreto-Lei n.º 1/2000.",
            "Decreto-Lei n.º 1/2000",
        ),
        (
            "O disposto neste capítulo não prejudica a aplicação do regime previsto na Portaria n.º 1/2000.",
            "Portaria n.º 1/2000",
        ),
        (
            "O anexo da Portaria n.º 1/2000, que fixa os valores limite "
            "de emissão para os motores, passa a ter a seguinte redação:",
            "Portaria n.º 1/2000",
        ),
    ]
    for sentence, raw in historical_cases:
        start = sentence.index(raw)
        case_act = _act("eli/dec-lei/12/1990/p", [_article("dec__art_3", "3", sentence)])
        case_ref = {
            "raw": raw,
            "start": start,
            "end": start + len(raw),
            "source_eId": "dec__art_3",
            "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
        }
        assert all(
            item.taxonomy_class.value != "stale_reference"
            for item in stale_findings(case_act, [case_ref], set(), repealed, "sha")
        ), sentence
    # A saving clause about another article does not hide a later operative citation.
    distant = (
        "Sem prejuízo do disposto no artigo 9.º, ao incumprimento das obrigações das "
        "instituições de crédito e das empresas de seguros previstas no presente decreto-lei "
        "aplica-se o regime sancionatório previsto na Portaria n.º 1/2000."
    )
    distant_start = distant.index("Portaria n.º 1/2000")
    distant_act = _act("eli/dec-lei/12/1990/p", [_article("dec__art_3", "3", distant)])
    distant_ref = {
        "raw": "Portaria n.º 1/2000",
        "start": distant_start,
        "end": distant_start + len("Portaria n.º 1/2000"),
        "source_eId": "dec__art_3",
        "structure": {"target_act": "eli/port/1/2000/p", "selectors": []},
    }
    assert any(
        item.taxonomy_class.value == "stale_reference"
        for item in stale_findings(distant_act, [distant_ref], set(), repealed, "sha")
    )


def _act(canonical, articles, *, publication="2020-01-01", title="Diploma de teste"):
    return {
        "canonical_id": canonical,
        "title": title,
        "source_url": "https://diariodarepublica.pt/test",
        "publication_date": publication,
        "articles": articles,
    }


def _article(eid, number, text, *, epigrafe=""):
    return {
        "eId": eid,
        "number": number,
        "suffix": None,
        "state": "in_force",
        "text": text,
        "epigrafe": epigrafe,
        "numbers": [],
    }
