package fr.insa.ms.commerce.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("article")
public class Article {

	@Id
	@Column("id")
	private final Long id;

	@Column("nom")
	private final String nom;

	@Column("stock")
	private final long stock;

	public Article(Long id, String nom) {
		this(id, nom, 0);
	}

	@PersistenceCreator
	public Article(Long id, String nom, long stock) {
		this.id = id;
		this.nom = nom;
		this.stock = stock;
	}

	public Long getId() {
		return id;
	}

	public String getNom() {
		return nom;
	}

	public long getStock() {
		return stock;
	}

}
