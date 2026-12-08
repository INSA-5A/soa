package fr.insa.ms.commerce.controller;

import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import fr.insa.ms.commerce.model.Article;
import fr.insa.ms.commerce.repository.ArticleRepository;

@RestController
@RequestMapping("/article")
public class ArticleResource {

	private final ArticleRepository articleRepository;

	public ArticleResource(ArticleRepository articleRepository) {
		this.articleRepository = articleRepository;
	}

	@GetMapping("/{id}")
	public Article getArticle(@PathVariable long id) {
		return articleRepository.findById(id).orElse(null);
	}

	@PostMapping
	public Article createArticle(@RequestBody ArticleInformations articleInformations) {
		return articleRepository.save(new Article(null, articleInformations.getNom()));
	}

	@PutMapping("/{id}")
	public Article modifyArticle(@RequestBody ArticleInformations articleInformations, @PathVariable long id) {
		Article article = new Article(id, articleInformations.getNom());
		articleRepository.updateName(id, article.getNom());
		return article;
	}

	@DeleteMapping("/{id}")
	public void deleteArticle(@PathVariable long id) {
		articleRepository.deleteById(id);
	}

	public static class ArticleInformations {

		private String nom;

		public String getNom() {
			return nom;
		}

		public void setNom(String nom) {
			this.nom = nom;
		}

	}

}
