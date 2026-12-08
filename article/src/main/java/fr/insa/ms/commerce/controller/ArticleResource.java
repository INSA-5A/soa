package fr.insa.ms.commerce.controller;

import java.util.Optional;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.server.ResponseStatusException;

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

	@GetMapping("/{id}/stock")
	public boolean hasStock(@PathVariable long id, @RequestParam long quantite) {
		checkStock(quantite);
		return requireArticle(id).getStock() >= quantite;
	}

	@PostMapping
	public Article createArticle(@RequestBody ArticleInformations articleInformations) {
		long stock = articleInformations.getStock() == null ? 0 : articleInformations.getStock();
		checkStock(stock);
		return articleRepository.save(new Article(null, articleInformations.getNom(), stock));
	}

	@Transactional
	@PutMapping("/{id}")
	public Article modifyArticle(@RequestBody ArticleInformations articleInformations, @PathVariable long id) {
		Long stock = articleInformations.getStock();
		if (stock != null) {
			checkStock(stock);
		}
		articleRepository.updateDetails(id, articleInformations.getNom(), stock);
		return requireArticle(id);
	}

	@Transactional
	@PutMapping("/{id}/stock/returns/{returnId}")
	@ResponseStatus(HttpStatus.NO_CONTENT)
	public void restoreStock(@PathVariable long id, @PathVariable UUID returnId, @RequestBody long quantity) {
		if (quantity <= 0) {
			throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "La quantité retournée doit être positive");
		}
		boolean articleExists = articleRepository.lockById(id).isPresent();
		Optional<Long> recordedQuantity = articleRepository.findStockReturn(id, returnId.toString());
		if (recordedQuantity.isPresent()) {
			if (recordedQuantity.get() != quantity) {
				throw new ResponseStatusException(HttpStatus.CONFLICT, "Ce retour existe avec une autre quantité");
			}
			return;
		}
		if (!articleExists) {
			throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Article introuvable");
		}
		articleRepository.addStock(id, quantity);
		articleRepository.recordStockReturn(id, returnId.toString(), quantity);
	}

	@DeleteMapping("/{id}")
	public void deleteArticle(@PathVariable long id) {
		articleRepository.deleteById(id);
	}

	private Article requireArticle(long id) {
		return articleRepository.findById(id)
				.orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Article introuvable"));
	}

	private void checkStock(long stock) {
		if (stock < 0) {
			throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "La quantité doit être positive ou nulle");
		}
	}

	public static class ArticleInformations {

		private String nom;
		private Long stock;

		public String getNom() {
			return nom;
		}

		public void setNom(String nom) {
			this.nom = nom;
		}

		public Long getStock() {
			return stock;
		}

		public void setStock(Long stock) {
			this.stock = stock;
		}

	}

}
