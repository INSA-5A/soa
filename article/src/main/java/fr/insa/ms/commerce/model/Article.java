package fr.insa.ms.commerce.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("article")
public class Article {

	@Id
	@Column("id")
	private final Long id;

	@Column("nom")
	private final String nom;

	public Article(Long id, String nom) {
		this.id = id;
		this.nom = nom;
	}

	public Long getId() {
		return id;
	}

	public String getNom() {
		return nom;
	}

}
