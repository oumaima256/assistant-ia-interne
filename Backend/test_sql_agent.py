# test_orchestrator.py (à la racine de Backend/)
from app.orchestrator import router_graph

for q in ["Comment demander un congé ?", "Combien de tickets sont résolus ?"]:
    print("Question :", q)
    resultat = router_graph.ask(q)
    print("Agent utilisé :", resultat["agent_utilise"])
    print("Réponse :", resultat["reponse"])
    print("---")