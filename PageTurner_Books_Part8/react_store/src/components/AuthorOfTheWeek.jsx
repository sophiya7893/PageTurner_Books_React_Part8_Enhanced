
function AuthorOfTheWeek() {
  return (
    <section className="author-section">
      <div className="author-image">
        <img
          src="https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=600"
          alt="Featured author portrait"
        />
      </div>

      <div className="author-content">
        <span>MEET THE STORYTELLER</span>
        <h2>Author of the Week</h2>
        <h3>James Clear</h3>
        <p>
          Discover the writer behind inspiring ideas on habits,
          personal growth and meaningful everyday changes.
        </p>
        <a href="/authors">Explore Author →</a>
      </div>
    </section>
  );
}

export default AuthorOfTheWeek;
