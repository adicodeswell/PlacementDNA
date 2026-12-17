"""Read-only LangChain tools scoped to the 3 agent roles."""

from langchain_core.tools import tool

import db

TOPIC_TAXONOMY = [
    "DSA",
    "Arrays & Strings",
    "Trees & Graphs",
    "Dynamic Programming",
    "SQL & Databases",
    "Operating Systems",
    "Computer Networks",
    "OOP & System Design",
    "Web Development",
    "Projects & Resume",
    "HR & Behavioral",
]

TOPIC_RESOURCES = {
    "DSA": ["Striver A2Z DSA Sheet", "NeetCode 150"],
    "SQL & Databases": ["SQLBolt", "LeetCode Top SQL 50"],
    "Operating Systems": ["Gate Smashers OS Notes", "OSTEP Summary"],
    "OOP & System Design": ["Refactoring Guru", "System Design Primer"],
    "HR & Behavioral": ["STAR Method Templates", "Company Values Checklist"],
}


def build_tools(db_path: str) -> dict[str, list]:
    """Return read-only tool lists grouped by agent role."""

    @tool
    def lookup_company(name: str) -> dict:
        """Check if a company already exists in PlacementDNA and return its canonical name."""
        with db.get_session(db_path) as session:
            company = db.get_company_by_name(session, name)
            if company:
                return {"found": True, "company_id": company.id, "canonical_name": company.name}
            return {"found": False, "canonical_name": name.strip()}

    @tool
    def get_topic_taxonomy() -> list[str]:
        """Return the canonical list of placement interview topics."""
        return TOPIC_TAXONOMY

    @tool
    def find_similar_reports(query: str, company_name: str = "") -> list[dict]:
        """Find published reports similar to the draft using SQLite FTS5."""
        with db.get_session(db_path) as session:
            return db.search_experiences_fts(session, query, company_name or None, limit=5)

    @tool
    def get_report(experience_id: int) -> dict:
        """Fetch a single published experience report by ID."""
        with db.get_session(db_path) as session:
            exp = db.get_experience_by_id(session, experience_id)
            if exp is None:
                return {"error": "Not found"}
            return exp.model_dump()

    @tool
    def get_hiring_cycle(company_name: str) -> list[str]:
        """Return known hiring cycles for a given company."""
        with db.get_session(db_path) as session:
            return db.get_company_cycles(session, company_name)

    @tool
    def search_experiences(query: str, company_name: str = "") -> list[dict]:
        """Search published senior experiences for preparation evidence."""
        with db.get_session(db_path) as session:
            return db.search_experiences_fts(session, query, company_name or None, limit=6)

    @tool
    def get_company_intelligence(company_id: int) -> dict:
        """Get deterministic topic frequencies and sample size for a company."""
        with db.get_session(db_path) as session:
            intel = db.get_company_intelligence(session, company_id)
            if intel is None:
                return {"sample_size": 0, "experiences": []}
            return intel.model_dump()

    @tool
    def get_topic_resources(topic: str) -> list[str]:
        """Return curated study resources for a given topic."""
        for key, resources in TOPIC_RESOURCES.items():
            if key.lower() in topic.lower() or topic.lower() in key.lower():
                return resources
        return ["Practice past interview problems and review core concepts"]

    return {
        "intake": [lookup_company, get_topic_taxonomy],
        "quality": [find_similar_reports, get_report, get_hiring_cycle],
        "preparation": [search_experiences, get_company_intelligence, get_topic_resources],
    }
