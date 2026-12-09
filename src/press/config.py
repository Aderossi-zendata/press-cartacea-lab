"""Parametri comuni a tutti i task e nomi di schemi e tabelle."""
import argparse
from dataclasses import dataclass


@dataclass
class Config:
    catalogo: str
    prefisso: str
    run_id: str = "manuale"
    simula_errore: str = "no"

    def schema(self, livello: str) -> str:
        """Es. schema('silver') -> 'workspace.dev_silver'."""
        return f"{self.catalogo}.{self.prefisso}{livello}"

    def tabella(self, livello: str, nome: str) -> str:
        return f"{self.schema(livello)}.{nome}"


def leggi_parametri() -> Config:
    """Legge i parametri passati dal job (vedi 'parameters' in resources/*.job.yml)."""
    p = argparse.ArgumentParser()
    p.add_argument("--catalogo", default="workspace")
    p.add_argument("--prefisso", default="dev_")
    p.add_argument("--run_id", default="manuale")
    p.add_argument("--simula_errore", default="no")
    args, _ = p.parse_known_args()
    return Config(**vars(args))
