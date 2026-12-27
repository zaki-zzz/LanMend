package fastcdc

// Cut is LanMend's adapter for already-buffered data. nextChunk only reads
// the configured masks, sizes and Gear table. The application constructs one
// zero-seed chunker before starting workers and never mutates the table.
func (c *Chunker) Cut(data []byte) int {
	n, _ := c.nextChunk(data)
	return n
}
