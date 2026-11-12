from src.agent.rag import reindex

if __name__ == "__main__":
    count = reindex()
    print(f"Готово: в векторную базу добавлено {count} фрагментов.")
