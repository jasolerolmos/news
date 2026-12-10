import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    'article_db',
    Path(__file__).resolve().parents[1] / 'scripts' / 'article_db.py',
)
article_db = importlib.util.module_from_spec(spec)
spec.loader.exec_module(article_db)


class ArticleDatabaseTests(unittest.TestCase):
    def test_save_and_get_article_increments_hits(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / 'test_articles.db'
            url = 'https://elpais.com/espana/madrid/2026-11-09/ejemplo.html'
            self.assertIsNone(article_db.get_article(url, db_path))

            saved = article_db.save_article(
                {
                    'url': url,
                    'finalUrl': url,
                    'title': 'Titular de prueba',
                    'body': 'Cuerpo completo de la noticia almacenada en SQLite.',
                },
                db_path,
            )
            self.assertIsNotNone(saved)
            self.assertFalse(saved['cached'])
            self.assertEqual(saved['hitCount'], 1)

            cached = article_db.get_article(url, db_path)
            self.assertIsNotNone(cached)
            self.assertTrue(cached['cached'])
            self.assertEqual(cached['title'], 'Titular de prueba')
            self.assertEqual(cached['hitCount'], 2)

            stats = article_db.get_stats(db_path)
            self.assertEqual(stats['totalArticles'], 1)
            self.assertEqual(stats['totalReads'], 2)
            self.assertEqual(stats['webRequestsSaved'], 1)

    def test_empty_body_is_not_stored(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / 'test_articles.db'
            result = article_db.save_article(
                {
                    'url': 'https://abc.es/vacio.html',
                    'finalUrl': 'https://abc.es/vacio.html',
                    'title': 'Sin cuerpo',
                    'body': '   ',
                },
                db_path,
            )
            self.assertIsNone(result)
            self.assertIsNone(article_db.get_article('https://abc.es/vacio.html', db_path))


if __name__ == '__main__':
    unittest.main()
