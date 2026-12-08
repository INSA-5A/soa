package fr.insa.ms.commerce;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import fr.insa.ms.commerce.model.Article;
import fr.insa.ms.commerce.repository.ArticleRepository;

@SpringBootTest
@ActiveProfiles("test")
class ArticleApplicationTests {

	@Autowired
	private ArticleRepository articles;

	@Test
	void persistsArticlesInH2() {
		Article created = articles.save(new Article(null, "Original"));
		Long id = created.getId();

		assertThat(id).isNotNull();
		assertThat(articles.findById(id)).get().extracting(Article::getNom).isEqualTo("Original");

		articles.updateName(id, "Updated");
		assertThat(articles.findById(id)).get().extracting(Article::getNom).isEqualTo("Updated");

		articles.deleteById(id);
		assertThat(articles.findById(id)).isEmpty();
	}

}
