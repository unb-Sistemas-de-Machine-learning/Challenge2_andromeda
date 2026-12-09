"""Export aggregate-only source evaluations for local MLflow logging."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "anp": ("anp_retailers_2026_12_07", "recipient_synthetic_cnpj_anp_candidate", "avaliacao_incremento_anp.json", "candidate_anp"),
    "cadastur": ("cadastur_agencies_2026_q3", "recipient_synthetic_cnpj_cadastur_candidate", "avaliacao_incremento_cadastur.json", "candidate_cadastur"),
    "cnes": ("cnes_establishments_2026_12", "recipient_synthetic_cnpj_cnes_candidate", "avaliacao_incremento_cnes.json", "candidate_cnes"),
    "osm_norte": ("osm_norte_2026_12_07", "recipient_synthetic_cnpj_osm_norte_candidate", "avaliacao_incremento_osm_norte.json", "candidate_osm_norte"),
    "inep_pe": ("inep_pe_schools_2026_12_07", "recipient_synthetic_cnpj_inep_pe_candidate", "avaliacao_incremento_inep_pe.json", "candidate_inep_pe"),
    "emec_design": ("emec_design_subset_2026_12_07", "recipient_synthetic_cnpj_emec_design_candidate", "avaliacao_incremento_emec_design.json", "candidate_emec_design"),
    "cultura_viva": ("cultura_viva_spaces_2026_12_07", "recipient_synthetic_cnpj_cultura_viva_candidate", "avaliacao_incremento_cultura_viva.json", "candidate_cultura_viva"),
    "mapa_cultura": ("mapa_cultura_spaces_2026_12_07", "recipient_synthetic_cnpj_mapa_cultura_candidate", "avaliacao_incremento_mapa_cultura.json", "candidate_mapa_cultura"),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    for source, (folder, model, private_file, candidate_key) in SOURCES.items():
        source_audit = read(ROOT / "data/processed" / folder / "audit.json")
        public = read(ROOT / "models" / model / "evaluation.json")
        private = read(ROOT / "dadossensiveis" / private_file)
        # These evaluation JSONs contain only counts, scores and label names;
        # never copy private CSV rows or recipient names into MLflow artifacts.
        summary = {
            "source": source,
            "source_audit": source_audit,
            "source_version": public["source_version"],
            "added_names": public.get(f"{source}_added", public.get("added")),
            "test_synthetic_prior": public["prior_synthetic_cnpj"],
            "test_synthetic_candidate": public[candidate_key],
            "test_synthetic_unseen_prior": public["family_unseen_prior"],
            "test_synthetic_unseen_candidate": public[f"family_unseen_{source}"],
            "real_prior_aggregate": private["prior_synthetic_cnpj"],
            "real_candidate_aggregate": private[candidate_key],
            "real_unseen_prior_aggregate": private["family_unseen_prior"],
            "real_unseen_candidate_aggregate": private[f"family_unseen_{source}"],
            "decision": "rejected_no_robust_joint_gain",
            "privacy": "aggregates_only_no_recipient_rows",
        }
        output = ROOT / "models" / model / "mlflow_summary.json"
        output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(source, output)


if __name__ == "__main__":
    main()
