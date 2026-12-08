package fr.insa.ms.commerce;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpStatus;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.web.server.ResponseStatusException;

import fr.insa.ms.commerce.controller.ArticleResource;
import fr.insa.ms.commerce.controller.ArticleResource.ArticleInformations;
import fr.insa.ms.commerce.model.Article;
import fr.insa.ms.commerce.repository.ArticleRepository;

@SpringBootTest
@ActiveProfiles("test")
class ArticleApplicationTests {

	@Autowired
	private ArticleRepository articles;

	@Autowired
	private ArticleResource resource;

	@Test
	void persistsArticlesInH2() {
		Article created = articles.save(new Article(null, "Original"));
		Long id = created.getId();

		assertThat(id).isNotNull();
		assertThat(articles.findById(id)).get().extracting(Article::getNom).isEqualTo("Original");

		var details = new ArticleInformations();
		details.setNom("Updated");
		details.setStock(5L);
		assertThat(resource.modifyArticle(details, id).getStock()).isEqualTo(5);
		assertThat(articles.findById(id)).get().extracting(Article::getNom).isEqualTo("Updated");

		details.setNom("Renamed");
		details.setStock(null);
		assertThat(resource.modifyArticle(details, id).getStock()).isEqualTo(5);
		assertThat(resource.hasStock(id, 5)).isTrue();
		assertThat(resource.hasStock(id, 6)).isFalse();

		articles.deleteById(id);
		assertThat(articles.findById(id)).isEmpty();
	}

	@Test
	void appliesAStockReturnOnlyOnce() {
		long id = articles.save(new Article(null, "Original", 3)).getId();
		UUID returnId = UUID.randomUUID();

		resource.restoreStock(id, returnId, 2);
		resource.restoreStock(id, returnId, 2);
		assertThatThrownBy(() -> resource.restoreStock(id, returnId, 4))
				.isInstanceOfSatisfying(ResponseStatusException.class,
						exception -> assertThat(exception.getStatusCode()).isEqualTo(HttpStatus.CONFLICT));
		assertThat(resource.getArticle(id).getStock()).isEqualTo(5);
	}

}
