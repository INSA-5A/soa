package fr.insa.ms.commerce.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("client")
public class Client {

	@Id
	@Column("id")
	private final Long id;
	@Column("nom")
	private String nom;
	@Column("address")
	private String address;
	@Column("mail")
	private String mail;

	public Client(Long id, String nom, String address, String mail) {
		super();
		this.id = id;
		this.nom = nom;
		this.address = address;
		this.mail = mail;
	}

	public String getNom() {
		return nom;
	}

	public void setNom(String nom) {
		this.nom = nom;
	}

	public String getAddress() {
		return address;
	}

	public void setAddress(String address) {
		this.address = address;
	}

	public String getMail() {
		return mail;
	}

	public void setMail(String mail) {
		this.mail = mail;
	}

	public Long getId() {
		return id;
	}
	
	@Override
	public String toString() {
		return "{id=" + id + ",nom=" + nom + ",address=" + address + ",mail=" + mail + "}";
	}

}
