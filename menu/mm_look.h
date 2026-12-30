/* Two looks for one key: the game as the console drew it, or with the improvements the player has chosen. The
 * improvements stay as they are set; "Original" only does without them for a while. All of it is picture and sound,
 * the game computes the same in both. Main thread, while a game runs. */
#ifndef MM_LOOK_H
#define MM_LOOK_H

namespace mm {

class Look {
public:
    void tick(bool original, bool online);   /* once a picture */
    void restore();                          /* before the picture goes away */

private:
    void leave_improvements();
    void wide(bool on);
    bool plain_ = false, narrow_ = false, sound_ = false;
    int hd_ = 1, edges_ = 0, textures_ = 0;
    char values_[6][32] = {};
};

}
#endif
