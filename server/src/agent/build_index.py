import asyncio

from src.agent.rag import client, reindex


async def main():
    try:
        count = await reindex()
        print(f"Готово: в векторную базу добавлено {count} фрагментов.")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
